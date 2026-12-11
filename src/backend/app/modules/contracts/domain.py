from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from app.modules.extraction.public import Contract, ContractParty, RiskCategory, RiskFlag
from app.shared.tax_id import is_valid_tax_id

MAX_PAYMENT_DAYS = 30
MAX_DAILY_PENALTY_PERCENT = Decimal("0.1")
HIGH_PREPAYMENT_PERCENT = Decimal(50)
EXPIRING_WITHIN = timedelta(days=30)
# Days before the end date at which a reminder is sent; the smallest one reached wins.
REMINDER_DAYS = (30, 7, 1)


class Severity(StrEnum):
    ERROR = "error"  # missing or wrong data
    WARNING = "warning"  # a risk for a lawyer to look at


class Decision(StrEnum):
    AUTO = "auto"
    REVIEW = "review"


class ContractState(StrEnum):
    ACTIVE = "active"
    EXPIRING = "expiring"
    EXPIRED = "expired"
    OPEN_ENDED = "open_ended"


def contract_state(end_date: date | None, auto_renewal: bool | None, today: date) -> ContractState:
    if end_date is None:
        return ContractState.OPEN_ENDED
    if end_date < today:
        # A renewing contract keeps running; its next end date is not printed anywhere.
        return ContractState.ACTIVE if auto_renewal else ContractState.EXPIRED
    if end_date - today <= EXPIRING_WITHIN:
        return ContractState.EXPIRING
    return ContractState.ACTIVE


def reminder_due(
    end_date: date | None, auto_renewal: bool | None, today: date, sent: Iterable[int]
) -> int | None:
    """The reminder (days before the end) to send today, if any.

    Only the closest threshold is sent, so a contract registered or checked late does not get
    every earlier reminder at once. Renewing contracts keep running and get none.
    """
    if end_date is None or auto_renewal or end_date < today:
        return None
    days_left = (end_date - today).days
    reached = [days for days in REMINDER_DAYS if days_left <= days]
    if not reached:
        return None
    due = min(reached)
    return None if due in set(sent) else due


class ContractRule(StrEnum):
    MISSING_FIELD = "missing_field"
    INVALID_TAX_ID = "invalid_tax_id"
    MISSING_BANK_ACCOUNT = "missing_bank_account"
    EXPIRED = "contract_expired"
    END_BEFORE_START = "end_before_start"
    NO_END_DATE = "no_end_date"
    AUTO_RENEWAL = "auto_renewal"
    LONG_PAYMENT_TERM = "long_payment_term"
    HIGH_PREPAYMENT = "high_prepayment"
    HIGH_PENALTY = "high_penalty"
    ONE_SIDED_PENALTY = "one_sided_penalty"
    ONE_SIDED_TERMINATION = "one_sided_termination"
    RISK_FLAG = "risk_flag"


@dataclass(frozen=True)
class Issue:
    rule: ContractRule
    severity: Severity
    message: str
    field_path: str | None = None
    params: Mapping[str, str] = field(default_factory=dict)


# An LLM flag of these categories repeats what a rule already reported.
_RULE_CATEGORIES: Mapping[ContractRule, RiskCategory] = {
    ContractRule.AUTO_RENEWAL: RiskCategory.AUTO_RENEWAL,
    ContractRule.LONG_PAYMENT_TERM: RiskCategory.LONG_PAYMENT_TERM,
    ContractRule.HIGH_PREPAYMENT: RiskCategory.PREPAYMENT,
    ContractRule.ONE_SIDED_PENALTY: RiskCategory.ONE_SIDED_PENALTY,
    ContractRule.ONE_SIDED_TERMINATION: RiskCategory.ONE_SIDED_TERMINATION,
}

_SIDES = ("supplier", "customer")


def analyze(contract: Contract, *, today: date) -> list[Issue]:
    issues = [
        *check_required_fields(contract),
        *check_parties(contract),
        *check_term(contract, today),
        *check_payment(contract),
        *check_penalties(contract),
        *check_termination(contract),
    ]
    return [*issues, *risk_flag_issues(contract.risk_flags, {i.rule for i in issues})]


def decide(issues: Iterable[Issue]) -> Decision:
    """Any finding, a risk included, needs a human: contracts are rare and costly to get wrong."""
    return Decision.REVIEW if any(True for _ in issues) else Decision.AUTO


def check_required_fields(contract: Contract) -> list[Issue]:
    required = {
        "number": (contract.number, Severity.WARNING),
        "signed_date": (contract.signed_date, Severity.WARNING),
        "subject": (contract.subject, Severity.WARNING),
        "supplier.name": (contract.supplier.name, Severity.ERROR),
        "customer.name": (contract.customer.name, Severity.ERROR),
        "supplier.tax_id": (contract.supplier.tax_id, Severity.ERROR),
        "customer.tax_id": (contract.customer.tax_id, Severity.ERROR),
    }
    return [
        Issue(ContractRule.MISSING_FIELD, severity, f"{path} is missing", path, {"field": path})
        for path, (value, severity) in required.items()
        if _is_blank(value)
    ]


def check_parties(contract: Contract) -> list[Issue]:
    issues = []
    for side, party in _parties(contract):
        if party.tax_id and is_valid_tax_id(party.tax_id) is False:
            issues.append(
                Issue(
                    ContractRule.INVALID_TAX_ID,
                    Severity.ERROR,
                    f"The {side} tax ID {party.tax_id} has an invalid checksum",
                    f"{side}.tax_id",
                    {"tax_id": party.tax_id},
                )
            )
    # The customer pays, so only the supplier's account matters for payments.
    if not _is_blank(contract.supplier.name) and _is_blank(contract.supplier.bank_account):
        issues.append(
            Issue(
                ContractRule.MISSING_BANK_ACCOUNT,
                Severity.WARNING,
                "The supplier's bank account is missing",
                "supplier.bank_account",
            )
        )
    return issues


def check_term(contract: Contract, today: date) -> list[Issue]:
    start, end = contract.start_date, contract.end_date
    if start and end and end < start:
        return [
            Issue(
                ContractRule.END_BEFORE_START,
                Severity.ERROR,
                f"The contract ends ({end}) before it starts ({start})",
                "end_date",
                {"start_date": start.isoformat(), "end_date": end.isoformat()},
            )
        ]
    issues = []
    if end is None:
        issues.append(
            Issue(
                ContractRule.NO_END_DATE,
                Severity.WARNING,
                "The contract has no end date",
                "end_date",
            )
        )
    elif end < today and not contract.auto_renewal:
        issues.append(
            Issue(
                ContractRule.EXPIRED,
                Severity.ERROR,
                f"The contract expired on {end}",
                "end_date",
                {"end_date": end.isoformat()},
            )
        )
    if contract.auto_renewal:
        issues.append(
            Issue(
                ContractRule.AUTO_RENEWAL,
                Severity.WARNING,
                "The contract is renewed automatically unless a party objects",
                "auto_renewal",
            )
        )
    return issues


def check_payment(contract: Contract) -> list[Issue]:
    issues = []
    days = contract.payment_due_days
    if days is not None and days > MAX_PAYMENT_DAYS:
        issues.append(
            Issue(
                ContractRule.LONG_PAYMENT_TERM,
                Severity.WARNING,
                f"Payment is due {days} days after delivery (more than {MAX_PAYMENT_DAYS})",
                "payment_due_days",
                {"days": str(days), "limit": str(MAX_PAYMENT_DAYS), "against": "supplier"},
            )
        )
    prepayment = contract.prepayment_percent
    if prepayment is not None and prepayment >= HIGH_PREPAYMENT_PERCENT:
        issues.append(
            Issue(
                ContractRule.HIGH_PREPAYMENT,
                Severity.WARNING,
                f"{_percent(prepayment)} % of the price is paid in advance",
                "prepayment_percent",
                {"percent": _percent(prepayment), "against": "customer"},
            )
        )
    return issues


def check_penalties(contract: Contract) -> list[Issue]:
    issues = []
    for index, penalty in enumerate(contract.penalties):
        rate = penalty.rate_percent
        if penalty.period == "day" and rate is not None and rate > MAX_DAILY_PENALTY_PERCENT:
            issues.append(
                Issue(
                    ContractRule.HIGH_PENALTY,
                    Severity.WARNING,
                    f"Penalty of {_percent(rate)} % per day is above "
                    f"{_percent(MAX_DAILY_PENALTY_PERCENT)} %",
                    f"penalties[{index}].rate_percent",
                    {
                        "rate": _percent(rate),
                        "limit": _percent(MAX_DAILY_PENALTY_PERCENT),
                        "against": penalty.payer or "",
                    },
                )
            )
    payers = {p.payer for p in contract.penalties if p.payer is not None}
    if len(payers) == 1:
        [payer] = payers
        issues.append(
            Issue(
                ContractRule.ONE_SIDED_PENALTY,
                Severity.WARNING,
                f"Only the {payer} is liable for penalties",
                "penalties",
                {"against": payer},
            )
        )
    return issues


def check_termination(contract: Contract) -> list[Issue]:
    side = contract.unilateral_termination
    if side not in _SIDES:
        return []
    assert side is not None
    other = _other_side(side)
    return [
        Issue(
            ContractRule.ONE_SIDED_TERMINATION,
            Severity.WARNING,
            f"Only the {side} may terminate the contract unilaterally",
            "unilateral_termination",
            {"side": side, "against": other},
        )
    ]


def risk_flag_issues(flags: Iterable[RiskFlag], fired: set[ContractRule]) -> list[Issue]:
    covered = {_RULE_CATEGORIES[rule] for rule in fired if rule in _RULE_CATEGORIES}
    return [
        Issue(
            ContractRule.RISK_FLAG,
            Severity.WARNING,
            flag.note or f"Clause flagged as {flag.category.value}",
            f"risk_flags[{index}]",
            {
                "category": flag.category.value,
                "against": flag.against or "",
                "quote": flag.quote,
                "note": flag.note or "",
            },
        )
        for index, flag in enumerate(flags)
        if flag.category not in covered
    ]


def _parties(contract: Contract) -> list[tuple[str, ContractParty]]:
    return [("supplier", contract.supplier), ("customer", contract.customer)]


def _other_side(side: str) -> str:
    return "customer" if side == "supplier" else "supplier"


def _percent(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _is_blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


@dataclass(frozen=True)
class ContractTerms:
    """The approved values of a registered contract that invoices are checked against."""

    document_id: UUID
    number: str | None
    signed_date: date | None
    currency: str | None
    total_amount: Decimal | None
    amount_includes_vat: bool | None
    start_date: date | None
    end_date: date | None
    auto_renewal: bool | None
    customer_tax_key: str | None
