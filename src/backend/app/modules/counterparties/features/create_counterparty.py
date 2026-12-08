from fastapi import APIRouter, status

from app.modules.counterparties.models import Counterparty
from app.modules.counterparties.queries import ensure_tax_id_free
from app.modules.counterparties.schemas import CounterpartyIn, CounterpartyOut
from app.shared.db import SessionDep

router = APIRouter(tags=["counterparties"])


@router.post(
    "/counterparties",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Tax ID is already registered"}},
)
async def create_counterparty(body: CounterpartyIn, session: SessionDep) -> CounterpartyOut:
    await ensure_tax_id_free(session, body.tax_id)
    counterparty = Counterparty()
    counterparty.set_identity(body.name, body.tax_id, body.aliases)
    session.add(counterparty)
    await session.commit()
    await session.refresh(counterparty)
    return CounterpartyOut.from_model(counterparty)
