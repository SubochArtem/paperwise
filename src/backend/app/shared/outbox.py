from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import DateTime, Index, String, Text, delete, func, select
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base
from app.shared.events import Consumer, Event, EventRegistry

logger = structlog.get_logger(__name__)


class OutboxMessage(Base):
    __tablename__ = "outbox"
    __table_args__ = (
        Index(
            "ix_outbox_pending",
            "created_at",
            postgresql_where="processed_at IS NULL",
        ),
        {"schema": "shared"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(200))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text)


class ProcessedEvent(Base):
    __tablename__ = "processed_events"
    __table_args__ = {"schema": "shared"}  # noqa: RUF012

    consumer: Mapped[str] = mapped_column(String(200), primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


type Enqueue = Callable[[str, UUID], Awaitable[None]]


def publish(session: AsyncSession, event: Event) -> None:
    session.add(
        OutboxMessage(
            id=event.event_id,
            event_type=event.event_type,
            payload=event.model_dump(mode="json"),
            created_at=event.occurred_at,
        )
    )


async def dispatch_pending(
    session: AsyncSession,
    registry: EventRegistry,
    enqueue: Enqueue,
    batch_size: int = 100,
) -> int:
    messages = await session.scalars(
        select(OutboxMessage)
        .where(OutboxMessage.processed_at.is_(None))
        .order_by(OutboxMessage.created_at)
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )
    dispatched = 0
    for message in messages:
        try:
            for consumer in registry.consumers_for(message.event_type):
                await enqueue(consumer.name, message.id)
        except Exception as exc:
            message.attempts += 1
            message.last_error = repr(exc)
            logger.warning("outbox_dispatch_failed", event_id=str(message.id), error=repr(exc))
            continue
        message.processed_at = datetime.now(UTC)
        dispatched += 1
    await session.commit()
    return dispatched


async def purge_processed(session: AsyncSession, older_than: timedelta) -> int:
    """Deletes dispatched messages and consumer receipts older than the cutoff; returns messages."""
    cutoff = datetime.now(UTC) - older_than
    result = await session.execute(
        delete(OutboxMessage).where(OutboxMessage.processed_at < cutoff).returning(OutboxMessage.id)
    )
    purged = len(result.all())
    await session.execute(delete(ProcessedEvent).where(ProcessedEvent.processed_at < cutoff))
    await session.commit()
    return purged


@dataclass(frozen=True)
class OutboxStats:
    pending: int
    failing: int
    oldest_pending_age_seconds: float | None


async def outbox_stats(session: AsyncSession) -> OutboxStats:
    row = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(OutboxMessage.attempts > 0),
                func.extract("epoch", func.now() - func.min(OutboxMessage.created_at)),
            ).where(OutboxMessage.processed_at.is_(None))
        )
    ).one()
    pending, failing, age = row
    return OutboxStats(pending, failing, float(age) if age is not None else None)


async def handle_event(
    session: AsyncSession,
    registry: EventRegistry,
    consumer_name: str,
    event_id: UUID,
) -> bool:
    """Runs the consumer once per event; returns False if it was already processed."""
    consumer = registry.get(consumer_name)
    event = await _claim(session, consumer, event_id)
    if event is None:
        return False
    try:
        await consumer.handler(session, event)
        await session.commit()
    except BaseException:
        await session.rollback()
        raise
    return True


async def give_up_event(
    session: AsyncSession,
    registry: EventRegistry,
    consumer_name: str,
    event_id: UUID,
    error: Exception,
) -> bool:
    """Runs the consumer's give-up handler; returns False if there is none or the event is done."""
    consumer = registry.get(consumer_name)
    if consumer.on_give_up is None:
        return False
    event = await _claim(session, consumer, event_id)
    if event is None:
        return False
    try:
        await consumer.on_give_up(session, event, error)
        await session.commit()
    except BaseException:
        await session.rollback()
        raise
    return True


async def _claim(session: AsyncSession, consumer: Consumer[Any], event_id: UUID) -> Event | None:
    message = await session.get(OutboxMessage, event_id)
    if message is None:
        raise LookupError(f"Outbox message {event_id} not found")

    # Concurrent duplicates block on the primary key until the first one commits or rolls back.
    claimed = await session.scalar(
        insert(ProcessedEvent)
        .values(consumer=consumer.name, event_id=event_id)
        .on_conflict_do_nothing()
        .returning(ProcessedEvent.event_id)
    )
    if claimed is None:
        await session.rollback()
        return None
    event: Event = consumer.event.model_validate(message.payload)
    return event
