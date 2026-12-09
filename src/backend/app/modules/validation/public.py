from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import public as documents
from app.modules.extraction.public import DocType, Invoice
from app.modules.validation.domain import Decision, Issue, Rule, Severity, decide, validate
from app.modules.validation.models import ValidationIssue, ValidationRun

__all__ = [
    "CheckResult",
    "Decision",
    "Issue",
    "Rule",
    "RuleCount",
    "Severity",
    "check_document",
    "rule_counts",
]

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


@dataclass(frozen=True)
class RuleCount:
    rule_code: str
    count: int


async def rule_counts(
    session: AsyncSession, since: datetime, limit: int, owner_id: UUID | None = None
) -> list[RuleCount]:
    """Most frequent issues of validation runs since `since` over one owner's documents
    (None: the organization's), most frequent first."""
    count = func.count(ValidationIssue.id)
    rows = await session.execute(
        select(ValidationIssue.rule_code, count)
        .join(ValidationRun, ValidationRun.id == ValidationIssue.run_id)
        .where(
            ValidationRun.created_at >= since,
            ValidationRun.document_id.in_(documents.document_ids_owned_by(owner_id)),
        )
        .group_by(ValidationIssue.rule_code)
        .order_by(count.desc(), ValidationIssue.rule_code)
        .limit(limit)
    )
    return [RuleCount(rule_code=r[0], count=r[1]) for r in rows]
