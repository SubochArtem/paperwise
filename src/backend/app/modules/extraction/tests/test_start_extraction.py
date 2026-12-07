from uuid import uuid7

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.events import DocumentReceived
from app.modules.extraction.events import ExtractionStarted
from app.modules.extraction.features.start_extraction import start_extraction
from app.shared.outbox import OutboxMessage


async def test_publishes_extraction_started(session: AsyncSession) -> None:
    received = DocumentReceived(
        document_id=uuid7(),
        file_key="documents/ab/abc",
        mime_type="application/pdf",
        source="upload",
    )

    await start_extraction(session, received)
    await session.flush()

    message = await session.scalar(select(OutboxMessage))
    assert message is not None
    assert message.event_type == ExtractionStarted.event_type
    started = ExtractionStarted.model_validate(message.payload)
    assert (started.document_id, started.file_key, started.mime_type) == (
        received.document_id,
        received.file_key,
        received.mime_type,
    )
