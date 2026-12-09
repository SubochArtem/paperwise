from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.counterparties import public as counterparties
from app.modules.extraction.public import (
    SUPPLIER_MEMORY_EXAMPLE_COUNT,
    SUPPLIER_MEMORY_MIN_APPROVED,
    Invoice,
    Party,
)
from app.modules.review import public as review


class ApprovedSupplierExamples:
    """Composes counterparties and review for extraction (they cannot call each other directly)."""

    async def __call__(self, session: AsyncSession, supplier: Party) -> Sequence[Invoice]:
        match = await counterparties.match(session, supplier.name, supplier.tax_id)
        if match is None or match.tax_id_conflict:
            return []
        approved, total = await review.approved_documents_for_counterparty(
            session, match.counterparty_id, limit=SUPPLIER_MEMORY_EXAMPLE_COUNT, offset=0
        )
        if total < SUPPLIER_MEMORY_MIN_APPROVED:
            return []
        return [a.invoice for a in approved]
