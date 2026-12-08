from datetime import date
from decimal import Decimal

from app.modules.extraction.public import DocType, Invoice
from app.modules.validation.public import Decision, Rule, check_document

TODAY = date(2026, 12, 8)


def invoice(**changes: object) -> Invoice:
    data: dict[str, object] = {
        "number": "1",
        "issue_date": "2026-12-01",
        "currency": "EUR",
        "supplier": {"name": "Unknown Supplier GmbH"},
        "lines": [{"description": "Service", "net_amount": "100.00"}],
        "net_total": "100.00",
        "gross_total": "100.00",
    }
    return Invoice.model_validate(data | changes)


def test_supplier_is_treated_as_known() -> None:
    result = check_document(DocType.INVOICE, invoice(), today=TODAY)

    assert result.issues == []
    assert result.decision == Decision.AUTO


def test_other_rules_still_apply() -> None:
    result = check_document(
        DocType.INVOICE,
        invoice(issue_date="2027-01-01"),
        today=TODAY,
        amount_limits={"EUR": Decimal(50)},
    )

    assert [issue.rule for issue in result.issues] == [Rule.FUTURE_DATE, Rule.AMOUNT_ABOVE_LIMIT]
    assert result.decision == Decision.REVIEW


def test_other_document_goes_to_review() -> None:
    result = check_document(DocType.OTHER, None, today=TODAY)

    assert [issue.rule for issue in result.issues] == [Rule.NOT_INVOICE]
    assert result.decision == Decision.REVIEW
