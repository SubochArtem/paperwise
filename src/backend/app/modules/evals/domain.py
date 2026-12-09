import math
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.modules.evals.schemas import FieldError, GroupMetrics, RunSummary
from app.modules.extraction.public import FINANCIAL_TYPES, DocType, Invoice

COST_QUANTUM = Decimal("0.000001")
RATIO_DIGITS = 4
P95 = 0.95
AUTO = "auto"

type FieldValue = str | Decimal | date

_QUOTES = str.maketrans(dict.fromkeys("«»„“”‟″", '"') | dict.fromkeys("‘’‚‛′", "'"))
_LINE_INDEX = re.compile(r"\[\d+\]")


def normalize_text(value: str) -> str:
    """OCR and models differ in quote styles, spacing and case; none of it is a data error."""
    text = unicodedata.normalize("NFKC", value).translate(_QUOTES)
    return " ".join(text.split()).casefold()


def flatten(invoice: Invoice | None) -> dict[str, FieldValue]:
    """Non-null fields by path: `supplier.name`, `lines[0].net_amount`, ..."""
    if invoice is None:
        return {}
    fields: dict[str, FieldValue] = {}

    def add(prefix: str, values: dict[str, object]) -> None:
        for name, value in values.items():
            if isinstance(value, str | Decimal | date):
                fields[f"{prefix}{name}"] = value

    data = invoice.model_dump()
    add("", data)
    add("supplier.", data["supplier"])
    add("buyer.", data["buyer"])
    for index, line in enumerate(data["lines"]):
        add(f"lines[{index}].", line)
    return fields


def values_equal(expected: FieldValue | None, actual: FieldValue | None) -> bool:
    if expected is None or actual is None:
        return expected is actual
    if isinstance(expected, str) and isinstance(actual, str):
        return normalize_text(expected) == normalize_text(actual)
    return expected == actual


def compare_invoices(
    expected: Invoice | None, actual: Invoice | None
) -> tuple[int, list[FieldError]]:
    """Returns the number of compared fields and the wrong ones.

    Fields null on both sides are not counted; lines are compared by position.
    """
    want, got = flatten(expected), flatten(actual)
    paths = list(want) + [path for path in got if path not in want]
    errors = [
        FieldError(path=path, expected=_show(want.get(path)), actual=_show(got.get(path)))
        for path in paths
        if not values_equal(want.get(path), got.get(path))
    ]
    return len(paths), errors


def _show(value: FieldValue | None) -> str | None:
    if value is None:
        return None
    return value.isoformat() if isinstance(value, date) else str(value)


@dataclass(frozen=True)
class SampleScore:
    variant: str | None
    expected_doc_type: DocType
    doc_type: DocType | None
    fields_total: int
    field_errors: list[FieldError]
    expected_issues: list[str]
    issues: list[str]
    decision: str | None  # None when the extraction failed
    expected_decision: str
    cost: Decimal | None
    latency_ms: int | None

    @property
    def failed(self) -> bool:
        return self.decision is None

    @property
    def field_accuracy(self) -> float | None:
        if self.fields_total == 0:
            return None
        return _ratio(self.fields_total - len(self.field_errors), self.fields_total)

    @property
    def exact_match(self) -> bool:
        return not self.failed and self.doc_type == self.expected_doc_type and not self.field_errors

    @property
    def missed_issues(self) -> list[str]:
        return [rule for rule in self.expected_issues if rule not in self.issues]


def score_sample(
    *,
    variant: str | None,
    expected_doc_type: DocType,
    expected_invoice: Invoice | None,
    expected_issues: Sequence[str],
    expected_decision: str,
    doc_type: DocType | None,
    invoice: Invoice | None,
    issues: Sequence[str],
    decision: str | None,
    cost: Decimal | None = None,
    latency_ms: int | None = None,
) -> SampleScore:
    # Invoice data of a document classified as something else is never used downstream.
    want = expected_invoice if expected_doc_type in FINANCIAL_TYPES else None
    got = invoice if doc_type in FINANCIAL_TYPES else None
    total, errors = compare_invoices(want, got)
    return SampleScore(
        variant=variant,
        expected_doc_type=expected_doc_type,
        doc_type=doc_type,
        fields_total=total,
        field_errors=errors,
        expected_issues=list(expected_issues),
        issues=list(issues),
        decision=decision,
        expected_decision=expected_decision,
        cost=cost,
        latency_ms=latency_ms,
    )


def summarize(scores: Sequence[SampleScore]) -> RunSummary:
    expected_issues = sum(len(s.expected_issues) for s in scores)
    missed = Counter(rule for s in scores for rule in s.missed_issues)
    field_errors = Counter(
        _LINE_INDEX.sub("[]", error.path) for s in scores for error in s.field_errors
    )
    costs = [s.cost for s in scores if s.cost is not None]
    total_cost = sum(costs, Decimal(0)).quantize(COST_QUANTUM) if costs else None
    latencies = sorted(s.latency_ms for s in scores if s.latency_ms is not None)
    by_variant: dict[str, list[SampleScore]] = defaultdict(list)
    for score in scores:
        by_variant[score.variant or "unknown"].append(score)
    return RunSummary(
        samples=len(scores),
        failed=sum(s.failed for s in scores),
        doc_type_accuracy=_share(scores, lambda s: s.doc_type == s.expected_doc_type),
        field_accuracy=_field_accuracy(scores),
        exact_match_rate=_share(scores, lambda s: s.exact_match),
        stp_rate=_share(scores, lambda s: s.decision == AUTO),
        expected_stp_rate=_share(scores, lambda s: s.expected_decision == AUTO),
        unsafe_auto=sum(s.decision == AUTO and not s.exact_match for s in scores),
        expected_issues=expected_issues,
        detected_issues=expected_issues - missed.total(),
        issue_recall=_ratio(expected_issues - missed.total(), expected_issues),
        missed_issues=dict(missed.most_common()),
        field_errors=dict(field_errors.most_common()),
        total_cost=total_cost,
        cost_per_document=(
            (total_cost / len(costs)).quantize(COST_QUANTUM) if total_cost is not None else None
        ),
        latency_ms_mean=round(statistics.fmean(latencies)) if latencies else None,
        latency_ms_p95=latencies[math.ceil(P95 * len(latencies)) - 1] if latencies else None,
        by_variant={
            variant: GroupMetrics(
                samples=len(group),
                field_accuracy=_field_accuracy(group),
                exact_match_rate=_share(group, lambda s: s.exact_match),
                stp_rate=_share(group, lambda s: s.decision == AUTO),
            )
            for variant, group in sorted(by_variant.items())
        },
    )


def _field_accuracy(scores: Iterable[SampleScore]) -> float | None:
    scores = list(scores)
    total = sum(s.fields_total for s in scores)
    return _ratio(total - sum(len(s.field_errors) for s in scores), total)


def _share[T](items: Sequence[T], predicate: Callable[[T], bool]) -> float:
    return _ratio(sum(predicate(item) for item in items), len(items)) or 0.0


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, RATIO_DIGITS) if whole else None
