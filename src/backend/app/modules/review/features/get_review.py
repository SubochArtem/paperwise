from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.modules.identity.public import CurrentUserDep
from app.modules.review.queries import get_visible_task, review_detail
from app.modules.review.schemas import ReviewDetail
from app.shared.db import SessionDep

router = APIRouter(tags=["review"])


@router.get(
    "/reviews/{review_id:uuid}",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Review not found"}},
)
async def get_review(review_id: UUID, session: SessionDep, user: CurrentUserDep) -> ReviewDetail:
    task = await get_visible_task(session, user, review_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    return await review_detail(session, task)
