from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from app.modules.contracts.domain import (
    ContractRule,
    ContractState,
    Decision,
    Severity,
    analyze,
    contract_state,
    decide,
    reminder_due,
)
from app.modules.extraction.public import Contract

TODAY = date(2026, 12, 11)

CLEAN: dict[str, Any] = {
    "number": "17/2026",
    "signed_date": "2026-01-15",
    "subject": "Техническая поддержка",
    "supplier": {"name": "ООО «Вектор»", "tax_id": "7707083893", "bank_account": "4070281000"},
    "customer": {"name": "ООО «Ромашка»", "tax_id": "7743013901"},
    "start_date": "2026-01-15",
    "end_date": "2027-06-30",
    "auto_renewal": False,
    "payment_due_days": 10,
    "penalties": [
        {"payer": "supplier", "rate_percent": "0.1", "period": "day"},
        {"payer": "customer", "rate_percent": "0.1", "period": "day"},
    ],
    "unilateral_termination": "both",
}


def contract(**changes: Any) -> Contract:
    return Contract.model_validate({**CLEAN, **changes})


def rules(c: Contract) -> list[ContractRule]:
    return [issue.rule for issue in analyze(c, today=TODAY)]


def test_clean_contract_has_no_issues_and_is_auto_approved() -> None:
    issues = analyze(contract(), today=TODAY)

    assert issues == []
    assert decide(issues) == Decision.AUTO


def test_any_issue_sends_the_contract_to_review() -> None:
    issues = analyze(contract(auto_renewal=True), today=TODAY)

    assert [i.severity for i in issues] == [Severity.WARNING]
    assert decide(issues) == Decision.REVIEW


def test_missing_parties_and_tax_ids_are_errors() -> None:
    issues = analyze(
        contract(number=None, customer={"name": " "}, supplier={"name": "ООО «Вектор»"}),
        today=TODAY,
    )

    by_path = {i.field_path: i.severity for i in issues if i.rule == ContractRule.MISSING_FIELD}
    assert by_path == {
        "number": Severity.WARNING,
        "customer.name": Severity.ERROR,
        "supplier.tax_id": Severity.ERROR,
        "customer.tax_id": Severity.ERROR,
    }
    assert ContractRule.MISSING_BANK_ACCOUNT in rules(contract(supplier={"name": "ООО «Вектор»"}))


def test_invalid_tax_id_checksum() -> None:
    [issue] = analyze(
        contract(customer={"name": "ООО «Ромашка»", "tax_id": "7743013902"}), today=TODAY
    )

    assert (issue.rule, issue.field_path) == (ContractRule.INVALID_TAX_ID, "customer.tax_id")


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"end_date": "2026-12-10"}, [ContractRule.EXPIRED]),
        ({"end_date": "2026-12-10", "auto_renewal": True}, [ContractRule.AUTO_RENEWAL]),
        ({"end_date": None}, [ContractRule.NO_END_DATE]),
        ({"start_date": "2027-01-01", "end_date": "2026-12-31"}, [ContractRule.END_BEFORE_START]),
    ],
)
def test_term(changes: dict[str, Any], expected: list[ContractRule]) -> None:
    assert rules(contract(**changes)) == expected


def test_payment_terms() -> None:
    assert rules(contract(payment_due_days=30, prepayment_percent="30")) == []
    [late, prepaid] = analyze(contract(payment_due_days=45, prepayment_percent="100"), today=TODAY)
    assert (late.rule, late.params["days"], late.params["against"]) == (
        ContractRule.LONG_PAYMENT_TERM,
        "45",
        "supplier",
    )
    assert (prepaid.rule, prepaid.params["percent"]) == (ContractRule.HIGH_PREPAYMENT, "100")


def test_penalties() -> None:
    [high, one_sided] = analyze(
        contract(penalties=[{"payer": "customer", "rate_percent": "0.5", "period": "day"}]),
        today=TODAY,
    )

    assert (high.rule, high.field_path) == (ContractRule.HIGH_PENALTY, "penalties[0].rate_percent")
    assert (high.params["rate"], high.params["against"]) == ("0.5", "customer")
    assert (one_sided.rule, one_sided.params["against"]) == (
        ContractRule.ONE_SIDED_PENALTY,
        "customer",
    )
    # A one-time fine is not a daily rate.
    assert ContractRule.HIGH_PENALTY not in rules(
        contract(
            penalties=[
                {"payer": "customer", "rate_percent": "5", "period": "once"},
                {"payer": "supplier", "rate_percent": "5", "period": "once"},
            ]
        )
    )


def test_one_sided_termination_works_against_the_other_side() -> None:
    [issue] = analyze(contract(unilateral_termination="customer"), today=TODAY)

    assert issue.rule == ContractRule.ONE_SIDED_TERMINATION
    assert (issue.params["side"], issue.params["against"]) == ("customer", "supplier")
    assert rules(contract(unilateral_termination="none")) == []


def test_llm_flags_become_warnings_unless_a_rule_said_the_same() -> None:
    issues = analyze(
        contract(
            auto_renewal=True,
            risk_flags=[
                {"category": "auto_renewal", "quote": "Договор пролонгируется"},
                {
                    "category": "unlimited_liability",
                    "against": "supplier",
                    "quote": "Исполнитель возмещает все убытки",
                    "note": "Ответственность не ограничена",
                },
            ],
        ),
        today=TODAY,
    )

    assert [i.rule for i in issues] == [ContractRule.AUTO_RENEWAL, ContractRule.RISK_FLAG]
    flag = issues[1]
    assert flag.field_path == "risk_flags[1]"
    assert flag.message == "Ответственность не ограничена"
    assert dict(flag.params) == {
        "category": "unlimited_liability",
        "against": "supplier",
        "quote": "Исполнитель возмещает все убытки",
        "note": "Ответственность не ограничена",
    }


@pytest.mark.parametrize(
    ("end_date", "auto_renewal", "state"),
    [
        (None, None, ContractState.OPEN_ENDED),
        (date(2026, 12, 10), False, ContractState.EXPIRED),
        (date(2026, 12, 10), True, ContractState.ACTIVE),
        (date(2027, 1, 10), False, ContractState.EXPIRING),
        (date(2027, 1, 11), False, ContractState.ACTIVE),
    ],
)
def test_contract_state(end_date: date | None, auto_renewal: bool | None, state: str) -> None:
    assert contract_state(end_date, auto_renewal, TODAY) == state


def test_percent_params_have_no_trailing_zeros() -> None:
    [issue] = analyze(
        contract(
            penalties=[
                {"payer": "customer", "rate_percent": Decimal("0.50"), "period": "day"},
                {"payer": "supplier", "rate_percent": "0.1", "period": "day"},
            ]
        ),
        today=TODAY,
    )
    assert issue.params["rate"] == "0.5"


REMINDER_TODAY = date(2026, 6, 1)


@pytest.mark.parametrize(
    ("days_left", "sent", "due"),
    [
        (31, set(), None),
        (30, set(), 30),
        (20, {30}, None),
        (7, {30}, 7),
        (5, set(), 7),  # registered late: only the closest reminder
        (1, {30, 7}, 1),
        (0, {30, 7}, 1),
        (0, {30, 7, 1}, None),
        (-1, set(), None),
    ],
)
def test_reminder_due(days_left: int, sent: set[int], due: int | None) -> None:
    end_date = date.fromordinal(REMINDER_TODAY.toordinal() + days_left)
    assert reminder_due(end_date, False, REMINDER_TODAY, sent) == due


def test_no_reminders_without_end_date_or_for_renewing_contracts() -> None:
    assert reminder_due(None, None, REMINDER_TODAY, ()) is None
    assert reminder_due(date(2026, 6, 5), True, REMINDER_TODAY, ()) is None
    assert reminder_due(date(2026, 6, 5), None, REMINDER_TODAY, ()) == 7
