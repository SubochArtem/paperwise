from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.modules.documents import public as documents
from app.modules.identity.public import CurrentUserDep
from app.modules.review.domain import ReviewStatus
from app.modules.review.models import ReviewTask
from app.modules.review.queries import review_summaries
from app.modules.review.schemas import ReviewSummary
from app.shared.db import SessionDep

router = APIRouter(tags=["review"])

MAX_LIMIT = 200


class ReviewList(BaseModel):
    items: list[ReviewSummary]
    total: int


@router.get("/reviews")
async def list_reviews(
    session: SessionDep,
    user: CurrentUserDep,
    status: ReviewStatus = ReviewStatus.PENDING,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ReviewList:
    query = select(ReviewTask).where(ReviewTask.status == status)
    if (visible := documents.visible_document_ids(user)) is not None:
        query = query.where(ReviewTask.document_id.in_(visible))
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    # The queue is worked oldest first; completed tasks are browsed newest first.
    order = (
        (ReviewTask.created_at, ReviewTask.id)
        if status == ReviewStatus.PENDING
        else (ReviewTask.completed_at.desc(), ReviewTask.id.desc())
    )
    tasks = list(await session.scalars(query.order_by(*order).limit(limit).offset(offset)))
    return ReviewList(items=await review_summaries(session, tasks), total=total or 0)
