import asyncio
import json
from collections.abc import AsyncIterator
from uuid import uuid7

import pytest
from fastapi.sse import ServerSentEvent
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.modules.documents.domain import DocumentSource, DocumentStatus
from app.modules.documents.features.change_status import change_status
from app.modules.documents.features.stream_document_statuses import status_events
from app.modules.documents.features.upload_document import receive_document
from app.modules.documents.models import Document
from app.modules.documents.notifications import STATUS_CHANNEL
from app.modules.documents.tests.factories import PDF
from app.modules.documents.tests.fakes import InMemoryFileStorage
from app.modules.identity.public import CurrentUser, Role
from app.shared.outbox import OutboxMessage
from app.shared.pg_notify import PgListener

STAFF = CurrentUser(id=uuid7(), email="staff@example.com", role=Role.REVIEWER)
DEMO = CurrentUser(id=uuid7(), email="demo@example.com", role=Role.DEMO)


@pytest.fixture
async def listener(database_url: str, engine: AsyncEngine) -> AsyncIterator[PgListener]:
    listener = PgListener(database_url, [STATUS_CHANNEL], reconnect_delay=0.05)
    await listener.start()
    async with asyncio.timeout(5):
        await listener.wait_connected()
    yield listener
    await listener.stop()


@pytest.fixture
async def committed_session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Notifications are sent only on commit, so these tests cannot use the rolled-back session."""
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
        await session.rollback()
        await session.execute(delete(Document))
        await session.execute(delete(OutboxMessage))
        await session.commit()


async def next_event(events: AsyncIterator[ServerSentEvent]) -> ServerSentEvent:
    async with asyncio.timeout(5):
        return await anext(events)


async def test_streams_status_changes_after_commit(
    listener: PgListener, committed_session: AsyncSession
) -> None:
    events = status_events(listener, STAFF)
    ready = await next_event(events)
    assert ready.event == "ready"

    result = await receive_document(
        committed_session,
        InMemoryFileStorage(),
        PDF,
        filename="invoice.pdf",
        source=DocumentSource.UPLOAD,
    )
    document_id = result.document.id
    await change_status(committed_session, document_id, DocumentStatus.EXTRACTING)
    await committed_session.rollback()
    await change_status(committed_session, document_id, DocumentStatus.FAILED, reason="boom")
    await committed_session.commit()

    received = await next_event(events)
    failed = await next_event(events)
    await events.aclose()

    assert received.event == "status"
    assert received.raw_data is not None
    assert json.loads(received.raw_data) == {
        "document_id": str(document_id),
        "owner_id": None,
        "status": "received",
        "previous_status": None,
    }
    assert failed.raw_data is not None
    assert json.loads(failed.raw_data) == {
        "document_id": str(document_id),
        "owner_id": None,
        "status": "failed",
        "previous_status": "received",
    }


async def test_demo_user_gets_only_own_documents(
    listener: PgListener, committed_session: AsyncSession
) -> None:
    events = status_events(listener, DEMO)
    assert (await next_event(events)).event == "ready"

    for owner_id, data in ((None, PDF), (DEMO.id, PDF + b"own")):
        await receive_document(
            committed_session,
            InMemoryFileStorage(),
            data,
            filename="invoice.pdf",
            source=DocumentSource.UPLOAD,
            owner_id=owner_id,
        )

    own = await next_event(events)
    await events.aclose()
    assert own.raw_data is not None
    assert json.loads(own.raw_data)["owner_id"] == str(DEMO.id)
