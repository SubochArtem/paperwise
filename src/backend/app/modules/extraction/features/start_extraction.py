from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.events import DocumentReceived
from app.modules.extraction.events import ExtractionStarted
from app.shared.outbox import publish


async def start_extraction(session: AsyncSession, event: DocumentReceived) -> None:
    # A separate step, so EXTRACTING is committed before the slow LLM call starts.
    publish(
        session,
        ExtractionStarted(
            document_id=event.document_id, file_key=event.file_key, mime_type=event.mime_type
        ),
    )
