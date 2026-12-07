from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentStatus
from app.modules.documents.features.change_status import change_status
from app.modules.review.events import DocumentApproved, ReviewRequired


async def on_review_required(session: AsyncSession, event: ReviewRequired) -> None:
    await change_status(session, event.document_id, DocumentStatus.NEEDS_REVIEW)


async def on_document_approved(session: AsyncSession, event: DocumentApproved) -> None:
    await change_status(
        session,
        event.document_id,
        DocumentStatus.APPROVED,
        reason=f"Approved by {event.approved_by}",
    )
