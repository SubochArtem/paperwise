from collections.abc import Collection
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.counterparties.domain import CounterpartyMatch, MatchMethod, match_counterparty
from app.modules.counterparties.models import Counterparty
from app.modules.counterparties.queries import candidates

__all__ = ["CounterpartyMatch", "MatchMethod", "get_names", "match"]


async def match(
    session: AsyncSession, name: str | None, tax_id: str | None
) -> CounterpartyMatch | None:
    return match_counterparty(name, tax_id, await candidates(session, tax_id))


async def get_names(session: AsyncSession, ids: Collection[UUID]) -> dict[UUID, str]:
    if not ids:
        return {}
    rows = await session.execute(
        select(Counterparty.id, Counterparty.name).where(Counterparty.id.in_(ids))
    )
    return {counterparty_id: name for counterparty_id, name in rows}
