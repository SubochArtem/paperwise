from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select

from app.modules.counterparties.models import Counterparty
from app.modules.counterparties.schemas import CounterpartyOut
from app.shared.db import SessionDep

router = APIRouter(tags=["counterparties"])

MAX_LIMIT = 200


class CounterpartyList(BaseModel):
    items: list[CounterpartyOut]
    total: int


@router.get("/counterparties")
async def list_counterparties(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=300)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CounterpartyList:
    query = select(Counterparty)
    if q and q.strip():
        pattern = (
            "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        )
        query = query.where(
            or_(
                Counterparty.name.ilike(pattern),
                Counterparty.tax_id.ilike(pattern),
                func.array_to_string(Counterparty.aliases, " ").ilike(pattern),
            )
        )
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = await session.scalars(
        query.order_by(func.lower(Counterparty.name), Counterparty.id).limit(limit).offset(offset)
    )
    return CounterpartyList(items=[CounterpartyOut.from_model(c) for c in rows], total=total or 0)
