from collections.abc import Sequence

from app.modules.evals.dataset import Sample
from app.modules.extraction.public import (
    SUPPLIER_MEMORY_EXAMPLE_COUNT,
    SUPPLIER_MEMORY_MIN_APPROVED,
    FindExamples,
    Invoice,
    Party,
)


class SupplierHistory:
    """Stands in for approved documents: ground truth of the other defect-free samples."""

    def __init__(self, samples: Sequence[Sample]) -> None:
        self._samples = [s for s in samples if s.invoice is not None and not s.expected_issues]

    def finder(self, current: Sample) -> FindExamples:
        async def find(supplier: Party) -> Sequence[Invoice]:
            if not supplier.tax_id and not supplier.name:
                return []
            matches = [
                s.invoice
                for s in self._samples
                if s.id != current.id
                and s.invoice is not None
                and _same_supplier(s.invoice.supplier, supplier)
            ]
            if len(matches) < SUPPLIER_MEMORY_MIN_APPROVED:
                return []
            return matches[:SUPPLIER_MEMORY_EXAMPLE_COUNT]

        return find


def _same_supplier(known: Party, seen: Party) -> bool:
    if known.tax_id and seen.tax_id:
        return known.tax_id == seen.tax_id
    return bool(known.name and known.name == seen.name)
