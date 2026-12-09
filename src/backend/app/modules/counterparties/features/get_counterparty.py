from uuid import UUID

from fastapi import APIRouter, status

from app.modules.counterparties.queries import get_or_404
from app.modules.counterparties.schemas import CounterpartyOut
from app.modules.identity.public import CurrentUserDep
from app.shared.db import SessionDep

router = APIRouter(tags=["counterparties"])


@router.get(
    "/counterparties/{counterparty_id:uuid}",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Counterparty not found"}},
)
async def get_counterparty(
    counterparty_id: UUID, session: SessionDep, user: CurrentUserDep
) -> CounterpartyOut:
    return CounterpartyOut.from_model(await get_or_404(session, user, counterparty_id))
