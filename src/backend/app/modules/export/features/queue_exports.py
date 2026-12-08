from uuid import uuid7

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.export.domain import JobStatus
from app.modules.export.events import ExportRequested
from app.modules.export.models import ExportJob, ExportTarget
from app.modules.review.events import DocumentApproved
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)


async def queue_exports(session: AsyncSession, event: DocumentApproved) -> None:
    """Creates one job per enabled target; a document without targets stays approved."""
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
