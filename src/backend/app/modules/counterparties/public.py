from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.counterparties.domain import CounterpartyMatch, MatchMethod, match_counterparty
from app.modules.counterparties.queries import candidates

__all__ = ["CounterpartyMatch", "MatchMethod", "match"]


async def match(
    session: AsyncSession, name: str | None, tax_id: str | None
) -> CounterpartyMatch | None:
    return match_counterparty(name, tax_id, await candidates(session, tax_id))
