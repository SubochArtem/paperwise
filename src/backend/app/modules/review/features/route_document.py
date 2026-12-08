import structlog
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction import public as extraction
from app.modules.review.domain import SYSTEM_APPROVER, ReviewStatus
from app.modules.review.events import DocumentApproved, ReviewRequired
from app.modules.review.models import ApprovedDocument, ReviewTask
from app.modules.validation.events import ValidationCompleted
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)


async def route_document(session: AsyncSession, event: ValidationCompleted) -> None:
    log = logger.bind(document_id=str(event.document_id), decision=event.decision)
    if await _already_routed(session, event):
        log.info("routing_skipped_already_routed")
        return

    if event.decision == "review":
        task = ReviewTask(
            document_id=event.document_id,
            extraction_id=event.extraction_id,
            validation_run_id=event.validation_run_id,
            counterparty_id=event.counterparty_id,
            status=ReviewStatus.PENDING,
        )
        session.add(task)
        await session.flush()
        log.info("review_required", review_task_id=str(task.id))
        publish(session, ReviewRequired(document_id=event.document_id, review_task_id=task.id))
        return

    result = await extraction.get_extraction(session, event.extraction_id)
    if result is None or result.invoice is None:
        raise LookupError(f"Extraction {event.extraction_id} has no invoice to approve")
    session.add(
        ApprovedDocument(
            document_id=event.document_id,
            extraction_id=event.extraction_id,
            data=result.invoice.model_dump(mode="json"),
            counterparty_id=event.counterparty_id,
            approved_by=SYSTEM_APPROVER,
        )
    )
    await session.flush()
    log.info("document_auto_approved")
    publish(
        session,
        DocumentApproved(
            document_id=event.document_id,
            extraction_id=event.extraction_id,
            approved_by=SYSTEM_APPROVER,
        ),
    )


async def _already_routed(session: AsyncSession, event: ValidationCompleted) -> bool:
    # Validation runs again only after a rerun, which is possible only before review;
    # a second routing event for the same document is therefore a duplicate.
    approved = exists().where(ApprovedDocument.document_id == event.document_id)
    pending = exists().where(
        ReviewTask.document_id == event.document_id, ReviewTask.status == ReviewStatus.PENDING
    )
    return bool(await session.scalar(select(approved | pending)))
