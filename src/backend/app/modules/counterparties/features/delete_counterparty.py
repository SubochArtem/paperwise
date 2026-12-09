from uuid import UUID

from fastapi import APIRouter, Response, status

from app.modules.counterparties.queries import get_or_404
from app.modules.identity.public import CurrentUserDep
from app.shared.db import SessionDep

router = APIRouter(tags=["counterparties"])


@router.delete(
    "/counterparties/{counterparty_id:uuid}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Counterparty not found"}},
)
async def delete_counterparty(
    counterparty_id: UUID, session: SessionDep, user: CurrentUserDep
) -> Response:
    await session.delete(await get_or_404(session, user, counterparty_id))
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
