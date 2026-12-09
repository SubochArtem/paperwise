from uuid import UUID

from fastapi import APIRouter, status

from app.modules.counterparties.queries import ensure_tax_id_free, get_or_404
from app.modules.counterparties.schemas import CounterpartyIn, CounterpartyOut
from app.modules.identity.public import CurrentUserDep
from app.shared.db import SessionDep

router = APIRouter(tags=["counterparties"])


@router.put(
    "/counterparties/{counterparty_id:uuid}",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Counterparty not found"},
        status.HTTP_409_CONFLICT: {"description": "Tax ID is already registered"},
    },
)
async def update_counterparty(
    counterparty_id: UUID, body: CounterpartyIn, session: SessionDep, user: CurrentUserDep
) -> CounterpartyOut:
    counterparty = await get_or_404(session, user, counterparty_id)
    await ensure_tax_id_free(session, counterparty.owner_id, body.tax_id, exclude=counterparty_id)
    counterparty.set_identity(body.name, body.tax_id, body.aliases)
    await session.commit()
    await session.refresh(counterparty)
    return CounterpartyOut.from_model(counterparty)
