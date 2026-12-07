from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentStatus
from app.modules.documents.features.change_status import change_status
from app.modules.documents.models import Document
from app.modules.extraction.events import ExtractionCompleted, ExtractionFailed, ExtractionStarted


async def on_extraction_started(session: AsyncSession, event: ExtractionStarted) -> None:
    await change_status(session, event.document_id, DocumentStatus.EXTRACTING)


async def on_extraction_completed(session: AsyncSession, event: ExtractionCompleted) -> None:
    # Written even when the transition is stale: a later event may have overtaken this one.
    await change_status(session, event.document_id, DocumentStatus.VALIDATING)
    await session.execute(
        update(Document)
        .where(Document.id == event.document_id)
        .values(doc_type=event.doc_type, page_count=event.page_count)
    )


async def on_extraction_failed(session: AsyncSession, event: ExtractionFailed) -> None:
    await change_status(session, event.document_id, DocumentStatus.FAILED, reason=event.reason)
