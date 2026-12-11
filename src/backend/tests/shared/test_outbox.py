from datetime import UTC, datetime, timedelta
from typing import ClassVar
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.events import Consumer, Event, EventRegistry
from app.shared.outbox import (
    OutboxMessage,
    ProcessedEvent,
    dispatch_pending,
    give_up_event,
    handle_event,
    outbox_stats,
    publish,
    purge_processed,
)


class InvoiceArrived(Event):
    event_type: ClassVar[str] = "test.InvoiceArrived"

    number: str


class Recorder:
    def __init__(self, fail: bool = False) -> None:
        self.received: list[InvoiceArrived] = []
        self.fail = fail

    async def __call__(self, _: AsyncSession, event: InvoiceArrived) -> None:
        self.received.append(event)
        if self.fail:
            raise RuntimeError("consumer failed")


class FakeQueue:
    def __init__(self, fail: bool = False) -> None:
        self.jobs: list[tuple[str, UUID]] = []
        self.fail = fail

    async def __call__(self, consumer: str, event_id: UUID) -> None:
        if self.fail:
            raise ConnectionError("redis is down")
        self.jobs.append((consumer, event_id))


async def published(session: AsyncSession, event: Event) -> OutboxMessage:
    publish(session, event)
    await session.commit()
    message = await session.get(OutboxMessage, event.event_id)
    assert message is not None
    return message


async def test_dispatch_enqueues_one_job_per_consumer_and_marks_processed(
    session: AsyncSession,
) -> None:
    registry = EventRegistry(
        [
            Consumer("a.on_invoice", InvoiceArrived, Recorder()),
            Consumer("b.on_invoice", InvoiceArrived, Recorder()),
        ]
    )
    event = InvoiceArrived(number="INV-1")
    message = await published(session, event)
    queue = FakeQueue()

    dispatched = await dispatch_pending(session, registry, queue)

    assert dispatched == 1
    assert queue.jobs == [("a.on_invoice", event.event_id), ("b.on_invoice", event.event_id)]
    assert message.processed_at is not None
    assert await dispatch_pending(session, registry, queue) == 0


async def test_dispatch_marks_event_without_consumers_processed(session: AsyncSession) -> None:
    message = await published(session, InvoiceArrived(number="INV-1"))

    await dispatch_pending(session, EventRegistry(), FakeQueue())

    assert message.processed_at is not None


async def test_dispatch_failure_keeps_message_pending_with_error(session: AsyncSession) -> None:
    registry = EventRegistry([Consumer("a.on_invoice", InvoiceArrived, Recorder())])
    message = await published(session, InvoiceArrived(number="INV-1"))

    dispatched = await dispatch_pending(session, registry, FakeQueue(fail=True))

    assert dispatched == 0
    assert message.processed_at is None
    assert message.attempts == 1
    assert message.last_error is not None
    assert "redis is down" in message.last_error
    pending = await session.scalars(
        select(OutboxMessage.id).where(OutboxMessage.processed_at.is_(None))
    )
    assert list(pending) == [message.id]


async def test_handle_event_runs_consumer_once(session: AsyncSession) -> None:
    recorder = Recorder()
    registry = EventRegistry([Consumer("a.on_invoice", InvoiceArrived, recorder)])
    event = InvoiceArrived(number="INV-1")
    await published(session, event)

    first = await handle_event(session, registry, "a.on_invoice", event.event_id)
    second = await handle_event(session, registry, "a.on_invoice", event.event_id)

    assert (first, second) == (True, False)
    assert recorder.received == [event]


async def test_consumers_of_same_event_are_tracked_separately(session: AsyncSession) -> None:
    first, second = Recorder(), Recorder()
    registry = EventRegistry(
        [
            Consumer("a.on_invoice", InvoiceArrived, first),
            Consumer("b.on_invoice", InvoiceArrived, second),
        ]
    )
    event = InvoiceArrived(number="INV-1")
    await published(session, event)

    await handle_event(session, registry, "a.on_invoice", event.event_id)
    await handle_event(session, registry, "b.on_invoice", event.event_id)

    assert first.received == second.received == [event]


async def test_failed_consumer_can_be_retried(session: AsyncSession) -> None:
    recorder = Recorder(fail=True)
    registry = EventRegistry([Consumer("a.on_invoice", InvoiceArrived, recorder)])
    event = InvoiceArrived(number="INV-1")
    await published(session, event)

    with pytest.raises(RuntimeError, match="consumer failed"):
        await handle_event(session, registry, "a.on_invoice", event.event_id)
    recorder.fail = False
    retried = await handle_event(session, registry, "a.on_invoice", event.event_id)

    assert retried is True
    assert len(recorder.received) == 2


async def test_handle_event_rejects_unknown_event(session: AsyncSession) -> None:
    registry = EventRegistry([Consumer("a.on_invoice", InvoiceArrived, Recorder())])

    with pytest.raises(LookupError):
        await handle_event(session, registry, "a.on_invoice", InvoiceArrived(number="X").event_id)


class GiveUpRecorder:
    def __init__(self) -> None:
        self.received: list[tuple[InvoiceArrived, Exception]] = []

    async def __call__(self, _: AsyncSession, event: InvoiceArrived, error: Exception) -> None:
        self.received.append((event, error))


async def test_give_up_runs_handler_once_and_marks_event_processed(session: AsyncSession) -> None:
    on_give_up = GiveUpRecorder()
    recorder = Recorder()
    registry = EventRegistry(
        [Consumer("a.on_invoice", InvoiceArrived, recorder, on_give_up=on_give_up)]
    )
    event = InvoiceArrived(number="INV-1")
    await published(session, event)
    error = RuntimeError("still failing")

    first = await give_up_event(session, registry, "a.on_invoice", event.event_id, error)
    second = await give_up_event(session, registry, "a.on_invoice", event.event_id, error)
    late_delivery = await handle_event(session, registry, "a.on_invoice", event.event_id)

    assert (first, second, late_delivery) == (True, False, False)
    assert on_give_up.received == [(event, error)]
    assert recorder.received == []


async def test_give_up_without_handler_does_nothing(session: AsyncSession) -> None:
    recorder = Recorder()
    registry = EventRegistry([Consumer("a.on_invoice", InvoiceArrived, recorder)])
    event = InvoiceArrived(number="INV-1")
    await published(session, event)

    gave_up = await give_up_event(
        session, registry, "a.on_invoice", event.event_id, RuntimeError("x")
    )

    assert gave_up is False
    assert await handle_event(session, registry, "a.on_invoice", event.event_id) is True


async def test_purge_deletes_only_old_processed_messages_and_receipts(
    session: AsyncSession,
) -> None:
    now = datetime.now(UTC)
    old = await published(session, InvoiceArrived(number="A"))
    recent = await published(session, InvoiceArrived(number="B"))
    pending = await published(session, InvoiceArrived(number="C"))
    old.processed_at = now - timedelta(days=30)
    recent.processed_at = now - timedelta(days=1)
    pending.created_at = now - timedelta(days=30)
    session.add_all(
        [
            ProcessedEvent(consumer="a", event_id=old.id, processed_at=now - timedelta(days=30)),
            ProcessedEvent(consumer="a", event_id=recent.id, processed_at=now - timedelta(days=1)),
        ]
    )
    await session.commit()

    purged = await purge_processed(session, timedelta(days=14))

    assert purged == 1
    remaining = set(await session.scalars(select(OutboxMessage.id)))
    assert remaining == {recent.id, pending.id}
    receipts = set(await session.scalars(select(ProcessedEvent.event_id)))
    assert receipts == {recent.id}


async def test_outbox_stats_count_pending_and_failing(session: AsyncSession) -> None:
    empty = await outbox_stats(session)
    assert (empty.pending, empty.failing, empty.oldest_pending_age_seconds) == (0, 0, None)

    old = await published(session, InvoiceArrived(number="A"))
    old.created_at = datetime.now(UTC) - timedelta(minutes=10)
    old.attempts = 2
    done = await published(session, InvoiceArrived(number="B"))
    done.processed_at = datetime.now(UTC)
    await published(session, InvoiceArrived(number="C"))
    await session.commit()

    stats = await outbox_stats(session)

    assert (stats.pending, stats.failing) == (2, 1)
    assert stats.oldest_pending_age_seconds is not None
    assert 590 < stats.oldest_pending_age_seconds < 900
