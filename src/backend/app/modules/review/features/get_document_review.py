from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.modules.documents import public as documents
from app.modules.identity.public import CurrentUserDep
from app.modules.review.models import ReviewTask
from app.modules.review.queries import review_summaries
from app.modules.review.schemas import ReviewSummary
from app.shared.db import SessionDep

router = APIRouter(tags=["review"])


@router.get(
    "/documents/{document_id:uuid}/review",
    responses={status.HTTP_404_NOT_FOUND: {"description": "The document has no review"}},
)
async def get_document_review(
    document_id: UUID, session: SessionDep, user: CurrentUserDep
) -> ReviewSummary:
    """The latest review task of the document (a rerun may create a new one)."""
    if await documents.get_visible_document(session, user, document_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The document has no review")
    task = await session.scalar(
        select(ReviewTask)
        .where(ReviewTask.document_id == document_id)
        .order_by(ReviewTask.created_at.desc(), ReviewTask.id.desc())
        .limit(1)
    )
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The document has no review")
    [summary] = await review_summaries(session, [task])
    return summary
