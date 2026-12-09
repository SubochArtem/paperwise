from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.counterparties import public as counterparties
from app.modules.extraction.public import Invoice, Party
from app.modules.review import public as review

MIN_APPROVED = 2
EXAMPLE_COUNT = 2


class ApprovedSupplierExamples:
    """Composes counterparties and review for extraction (they cannot call each other directly)."""

    async def __call__(self, session: AsyncSession, supplier: Party) -> Sequence[Invoice]:
        match = await counterparties.match(session, supplier.name, supplier.tax_id)
        if match is None or match.tax_id_conflict:
            return []
        approved, total = await review.approved_documents_for_counterparty(
            session, match.counterparty_id, limit=EXAMPLE_COUNT, offset=0
        )
        if total < MIN_APPROVED:
            return []
        return [a.invoice for a in approved]
