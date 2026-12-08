from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.modules.extraction.public import DocType, Invoice
from app.modules.validation.domain import Decision, Issue, Rule, Severity, decide, validate

__all__ = ["CheckResult", "Decision", "Issue", "Rule", "Severity", "check_document"]

# Need the counterparty registry and other documents; a standalone check cannot know them.
_CONTEXT_RULES = frozenset(
    {
        Rule.UNKNOWN_COUNTERPARTY,
        Rule.COUNTERPARTY_TAX_ID_MISMATCH,
        Rule.COUNTERPARTY_FUZZY_MATCH,
        Rule.DUPLICATE,
        Rule.AMOUNT_ANOMALY,
    }
)


@dataclass(frozen=True)
class CheckResult:
    issues: list[Issue]
    decision: Decision


def check_document(
    doc_type: DocType | None,
    invoice: Invoice | None,
    *,
    today: date,
    amount_limits: Mapping[str, Decimal] | None = None,
) -> CheckResult:
    """The validation rules that need no stored data; the supplier is treated as known."""
    issues = [
        issue
        for issue in validate(
            doc_type, invoice, today=today, counterparty=None, amount_limits=amount_limits
        )
        if issue.rule not in _CONTEXT_RULES
    ]
    return CheckResult(issues=issues, decision=decide(issues))
