from uuid import uuid7

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import public as documents
from app.modules.export.domain import JobStatus
from app.modules.export.events import ExportRequested
from app.modules.export.models import ExportJob, ExportTarget
from app.modules.review.events import DocumentApproved
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)


async def queue_exports(session: AsyncSession, event: DocumentApproved) -> None:
    """Creates one job per enabled target; a document without targets stays approved.
    Contracts are not exported: targets receive invoice data."""
    if event.is_contract:
        return
    document = await documents.get_document(session, event.document_id)
    if document is None:
        raise LookupError(f"Document {event.document_id} not found")
    if document.owner_id is not None:
        # Targets belong to the organization; a demo user's documents never leave Paperwise.
        logger.info("export_skipped_demo_document", document_id=str(event.document_id))
        return
    targets = await session.scalars(select(ExportTarget.id).where(ExportTarget.enabled))
    for target_id in targets:
        job_id = await session.scalar(
            insert(ExportJob)
            .values(
                id=uuid7(),
                document_id=event.document_id,
                target_id=target_id,
                status=JobStatus.PENDING,
            )
            .on_conflict_do_nothing()
            .returning(ExportJob.id)
        )
        if job_id is not None:
            publish(session, ExportRequested(job_id=job_id, document_id=event.document_id))
            logger.info(
                "export_queued",
                document_id=str(event.document_id),
                job_id=str(job_id),
                target_id=str(target_id),
            )
