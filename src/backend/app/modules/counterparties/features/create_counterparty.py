from fastapi import APIRouter, status

from app.modules.counterparties.models import Counterparty
from app.modules.counterparties.queries import ensure_tax_id_free
from app.modules.counterparties.schemas import CounterpartyIn, CounterpartyOut
from app.modules.identity.public import CurrentUserDep, owner_scope
from app.shared.db import SessionDep

router = APIRouter(tags=["counterparties"])


@router.post(
    "/counterparties",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Tax ID is already registered"}},
)
async def create_counterparty(
    body: CounterpartyIn, session: SessionDep, user: CurrentUserDep
) -> CounterpartyOut:
    owner_id = owner_scope(user)
    await ensure_tax_id_free(session, owner_id, body.tax_id)
    counterparty = Counterparty(owner_id=owner_id)
    counterparty.set_identity(body.name, body.tax_id, body.aliases)
    session.add(counterparty)
    await session.commit()
    await session.refresh(counterparty)
    return CounterpartyOut.from_model(counterparty)
