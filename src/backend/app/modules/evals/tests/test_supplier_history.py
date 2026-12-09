from pathlib import Path

from app.modules.evals.dataset import Sample
from app.modules.evals.supplier_history import SupplierHistory
from app.modules.extraction.public import DocType, Invoice, Party


def sample(sample_id: str, tax_id: str, issues: list[str] | None = None) -> Sample:
    return Sample(
        id=sample_id,
        file=f"{sample_id}.pdf",
        path=Path(f"{sample_id}.pdf"),
        mime_type="application/pdf",
        doc_type=DocType.INVOICE,
        invoice=Invoice(number=sample_id, supplier=Party(name="Acme", tax_id=tax_id)),
        expected_issues=issues or [],
        attributes={},
    )


async def test_examples_exclude_current_and_defective_samples() -> None:
    samples = [
        sample("a", "1"),
        sample("b", "1"),
        sample("c", "1"),
        sample("d", "1", ["wrong_totals"]),
        sample("e", "2"),
    ]
    history = SupplierHistory(samples)

    examples = await history.finder(samples[0])(Party(name="Acme", tax_id="1"))

    assert [e.number for e in examples] == ["b", "c"]


async def test_needs_two_other_samples() -> None:
    samples = [sample("a", "1"), sample("b", "1"), sample("e", "2")]
    history = SupplierHistory(samples)

    assert await history.finder(samples[0])(Party(name="Acme", tax_id="1")) == []
    assert await history.finder(samples[0])(Party(name="Other", tax_id="9")) == []
