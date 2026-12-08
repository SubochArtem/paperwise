from decimal import Decimal

from app.modules.evals.domain import (
    SampleScore,
    compare_invoices,
    normalize_text,
    score_sample,
    summarize,
)
from app.modules.extraction.public import DocType, Invoice


def invoice(**changes: object) -> Invoice:
    data: dict[str, object] = {
        "number": "INV-1",
        "issue_date": "2026-12-01",
        "currency": "EUR",
        "supplier": {"name": "ООО «Ромашка»", "tax_id": "7707083893"},
        "lines": [{"description": "Paper", "quantity": "2", "net_amount": "10.00"}],
        "gross_total": "12.00",
    }
    return Invoice.model_validate(data | changes)


def score(
    *,
    variant: str = "text",
    errors: int = 0,
    decision: str | None = "auto",
    expected_decision: str = "auto",
    expected_issues: tuple[str, ...] = (),
    issues: tuple[str, ...] = (),
    cost: str | None = "0.001",
    latency_ms: int | None = 1000,
) -> SampleScore:
    actual = invoice(gross_total="99") if errors else invoice()
    return score_sample(
        variant=variant,
        expected_doc_type=DocType.INVOICE,
        expected_invoice=invoice(),
        expected_issues=expected_issues,
        expected_decision=expected_decision,
        doc_type=DocType.INVOICE if decision else None,
        invoice=actual if decision else None,
        issues=issues,
        decision=decision,
        cost=Decimal(cost) if cost else None,
        latency_ms=latency_ms,
    )


def test_normalize_text_ignores_quotes_spacing_and_case() -> None:
    assert normalize_text('ООО  "Ромашка"') == normalize_text("ооо «Ромашка»")


def test_identical_invoices_have_no_errors() -> None:
    total, errors = compare_invoices(invoice(), invoice())

    assert total == 9
    assert errors == []


def test_amounts_compare_by_value() -> None:
    _, errors = compare_invoices(invoice(gross_total="12.00"), invoice(gross_total="12"))

    assert errors == []


def test_wrong_missing_and_extra_fields_are_errors() -> None:
    actual = invoice(number="INV-7", currency=None, due_date="2026-12-31")

    total, errors = compare_invoices(invoice(), actual)

    assert total == 10
    assert [(e.path, e.expected, e.actual) for e in errors] == [
        ("number", "INV-1", "INV-7"),
        ("currency", "EUR", None),
        ("due_date", None, "2026-12-31"),
    ]


def test_lines_compare_by_position() -> None:
    actual = invoice(lines=[{"description": "Paper", "quantity": "2", "net_amount": "10.00"}] * 2)

    _, errors = compare_invoices(invoice(), actual)

    assert [e.path for e in errors] == [
        "lines[1].description",
        "lines[1].quantity",
        "lines[1].net_amount",
    ]


def test_invoice_data_of_other_documents_is_ignored() -> None:
    result = score_sample(
        variant="text",
        expected_doc_type=DocType.OTHER,
        expected_invoice=None,
        expected_issues=["not_invoice"],
        expected_decision="review",
        doc_type=DocType.OTHER,
        invoice=invoice(),
        issues=["not_invoice"],
        decision="review",
    )

    assert result.fields_total == 0
    assert result.field_accuracy is None
    assert result.exact_match
    assert result.missed_issues == []


def test_failed_sample_is_not_an_exact_match() -> None:
    result = score_sample(
        variant="scan",
        expected_doc_type=DocType.INVOICE,
        expected_invoice=invoice(),
        expected_issues=["gross_total_mismatch"],
        expected_decision="review",
        doc_type=None,
        invoice=None,
        issues=[],
        decision=None,
    )

    assert result.failed
    assert not result.exact_match
    assert result.field_accuracy == 0
    assert result.missed_issues == ["gross_total_mismatch"]


def test_summary() -> None:
    scores = [
        score(),
        score(errors=1, decision="auto"),
        score(
            variant="scan",
            decision="review",
            expected_decision="review",
            expected_issues=("gross_total_mismatch", "invalid_tax_id"),
            issues=("gross_total_mismatch",),
            cost=None,
            latency_ms=3000,
        ),
        score(variant="scan", decision=None, cost=None, latency_ms=None),
    ]

    summary = summarize(scores)

    assert summary.samples == 4
    assert summary.failed == 1
    assert summary.doc_type_accuracy == 0.75
    assert summary.field_accuracy == 0.7222  # 26 of 36 fields
    assert summary.exact_match_rate == 0.5
    assert summary.stp_rate == 0.5
    assert summary.expected_stp_rate == 0.75
    assert summary.unsafe_auto == 1
    assert (summary.expected_issues, summary.detected_issues) == (2, 1)
    assert summary.issue_recall == 0.5
    assert summary.missed_issues == {"invalid_tax_id": 1}
    assert summary.field_errors["gross_total"] == 2
    assert summary.field_errors["lines[].net_amount"] == 1
    assert summary.total_cost == Decimal("0.002")
    assert summary.cost_per_document == Decimal("0.001")
    assert (summary.latency_ms_mean, summary.latency_ms_p95) == (1667, 3000)
    assert summary.by_variant["text"].exact_match_rate == 0.5
    assert summary.by_variant["scan"].stp_rate == 0
