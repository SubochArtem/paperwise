import re
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from uuid import UUID

from app.modules.counterparties.public import CounterpartyMatch, MatchMethod
from app.modules.extraction.public import FINANCIAL_TYPES, DocType, Invoice, InvoiceLine, Party

CENT = Decimal("0.01")
# Unit prices are often printed rounded to cents while the line total is computed exactly.
LINE_ROUNDING_PER_UNIT = Decimal("0.005")
MAX_INVOICE_AGE = timedelta(days=730)
ANOMALY_MIN_HISTORY = 3
ANOMALY_FACTOR = Decimal(3)
ANOMALY_HISTORY_SIZE = 20


class Severity(StrEnum):
    ERROR = "error"  # blocks auto-approval
    WARNING = "warning"  # shown to the reviewer, does not block


class Decision(StrEnum):
    AUTO = "auto"
    REVIEW = "review"


class Rule(StrEnum):
    NOT_INVOICE = "not_invoice"
    MISSING_FIELD = "missing_field"
    LINE_NET_MISMATCH = "line_net_mismatch"
    LINE_VAT_MISMATCH = "line_vat_mismatch"
    LINE_GROSS_MISMATCH = "line_gross_mismatch"
    NET_TOTAL_MISMATCH = "net_total_mismatch"
    VAT_TOTAL_MISMATCH = "vat_total_mismatch"
    GROSS_TOTAL_MISMATCH = "gross_total_mismatch"
    INVALID_TAX_ID = "invalid_tax_id"
    FUTURE_DATE = "future_date"
    OLD_DATE = "old_date"
    DUE_BEFORE_ISSUE = "due_before_issue"
    DUPLICATE = "duplicate"
    AMOUNT_ANOMALY = "amount_anomaly"
    AMOUNT_ABOVE_LIMIT = "amount_above_limit"
    NO_AMOUNT_LIMIT = "no_amount_limit"
    UNKNOWN_COUNTERPARTY = "unknown_counterparty"
    COUNTERPARTY_TAX_ID_MISMATCH = "counterparty_tax_id_mismatch"
    COUNTERPARTY_FUZZY_MATCH = "counterparty_fuzzy_match"


@dataclass(frozen=True)
class Issue:
    rule: Rule
    severity: Severity
    message: str
    field_path: str | None = None
    params: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class InvoiceKey:
    doc_type: str
    supplier_key: str | None
    number_key: str | None
    currency: str | None
    gross_total: Decimal | None


@dataclass(frozen=True)
class PriorInvoice:
    document_id: UUID
    key: InvoiceKey


def validate(
    doc_type: DocType | None,
    invoice: Invoice | None,
    *,
    today: date,
    counterparty: CounterpartyMatch | None,
    prior: Sequence[PriorInvoice] = (),
    supplier_totals: Sequence[Decimal] = (),
    amount_limits: Mapping[str, Decimal] | None = None,
) -> list[Issue]:
    """Runs all rules.

    `counterparty` is the registry entry matched to the supplier, None if none was found;
    `prior` holds other documents' invoices with the same number (duplicate check);
    `supplier_totals` holds the supplier's recent gross totals in the same currency;
    `amount_limits` maps a currency code to the largest gross total that may be auto-approved.
    """
    if doc_type not in FINANCIAL_TYPES or invoice is None:
        return [
            Issue(
                Rule.NOT_INVOICE,
                Severity.ERROR,
                "The document is not recognized as an invoice, act, UPD or waybill",
            )
        ]
    key = invoice_key(invoice, doc_type)
    return [
        *check_required_fields(invoice),
        *check_lines(invoice.lines),
        *check_totals(invoice),
        *check_tax_ids(invoice),
        *check_counterparty(invoice.supplier, counterparty),
        *check_dates(invoice, today),
        *check_duplicate(key, prior),
        *check_amount_anomaly(key.gross_total, supplier_totals),
        *check_amount_limit(key.currency, key.gross_total, amount_limits or {}),
    ]


def decide(issues: Iterable[Issue]) -> Decision:
    if any(issue.severity == Severity.ERROR for issue in issues):
        return Decision.REVIEW
    return Decision.AUTO


_REQUIRED_FIELDS: tuple[tuple[str, Severity], ...] = (
    ("number", Severity.ERROR),
    ("issue_date", Severity.ERROR),
    ("supplier.name", Severity.ERROR),
    ("gross_total", Severity.ERROR),
    ("currency", Severity.WARNING),
)


def check_required_fields(invoice: Invoice) -> list[Issue]:
    values = {
        "number": invoice.number,
        "issue_date": invoice.issue_date,
        "supplier.name": invoice.supplier.name,
        "gross_total": invoice.gross_total,
        "currency": invoice.currency,
    }
    issues = [
        Issue(Rule.MISSING_FIELD, severity, f"Field {path} is missing", path)
        for path, severity in _REQUIRED_FIELDS
        if _is_blank(values[path])
    ]
    if not invoice.lines:
        issues.append(
            Issue(Rule.MISSING_FIELD, Severity.WARNING, "The invoice has no line items", "lines")
        )
    return issues


def check_lines(lines: Sequence[InvoiceLine]) -> list[Issue]:
    issues: list[Issue] = []
    for i, line in enumerate(lines):
        path = f"lines[{i}]"
        q, price, net, rate, vat, gross = (
            line.quantity,
            line.unit_price,
            line.net_amount,
            line.vat_rate,
            line.vat_amount,
            line.gross_amount,
        )
        if q is not None and price is not None and net is not None:
            expected = q * price
            tolerance = CENT + abs(q) * LINE_ROUNDING_PER_UNIT
            # Prices may include VAT, then quantity x price is the gross amount.
            matches_gross = gross is not None and _close(expected, gross, tolerance)
            if not _close(expected, net, tolerance) and not matches_gross:
                issues.append(
                    _mismatch(
                        Rule.LINE_NET_MISMATCH,
                        f"{path}.net_amount",
                        f"Line {i + 1}: quantity x unit price",
                        expected,
                        net,
                    )
                )
        if net is not None and rate is not None and vat is not None:
            expected = _cents(net * rate / 100)
            if not _close(expected, vat, CENT):
                issues.append(
                    _mismatch(
                        Rule.LINE_VAT_MISMATCH,
                        f"{path}.vat_amount",
                        f"Line {i + 1}: VAT at {rate}%",
                        expected,
                        vat,
                    )
                )
        if net is not None and vat is not None and gross is not None:
            expected = net + vat
            if not _close(expected, gross, CENT):
                issues.append(
                    _mismatch(
                        Rule.LINE_GROSS_MISMATCH,
                        f"{path}.gross_amount",
                        f"Line {i + 1}: net + VAT",
                        expected,
                        gross,
                    )
                )
    return issues


def check_totals(invoice: Invoice) -> list[Issue]:
    issues: list[Issue] = []
    lines = invoice.lines
    # Each line may be rounded separately.
    sum_tolerance = CENT * max(1, len(lines))

    net_sum = _sum_all(line.net_amount for line in lines)
    if (
        net_sum is not None
        and invoice.net_total is not None
        and not _close(net_sum, invoice.net_total, sum_tolerance)
    ):
        issues.append(
            _mismatch(
                Rule.NET_TOTAL_MISMATCH,
                "net_total",
                "Sum of line net amounts",
                net_sum,
                invoice.net_total,
            )
        )

    vat_sum = _sum_all(line.vat_amount for line in lines)
    if (
        vat_sum is not None
        and invoice.vat_total is not None
        and not _close(vat_sum, invoice.vat_total, sum_tolerance)
    ):
        issues.append(
            _mismatch(
                Rule.VAT_TOTAL_MISMATCH,
                "vat_total",
                "Sum of line VAT amounts",
                vat_sum,
                invoice.vat_total,
            )
        )

    gross = invoice.gross_total
    if gross is None:
        return issues
    if invoice.net_total is not None and invoice.vat_total is not None:
        expected = invoice.net_total + invoice.vat_total
        if not _close(expected, gross, CENT):
            issues.append(
                _mismatch(
                    Rule.GROSS_TOTAL_MISMATCH, "gross_total", "Net total + VAT", expected, gross
                )
            )
        return issues
    gross_sum = _sum_all(line.gross_amount for line in lines)
    if gross_sum is not None and not _close(gross_sum, gross, sum_tolerance):
        issues.append(
            _mismatch(
                Rule.GROSS_TOTAL_MISMATCH,
                "gross_total",
                "Sum of line gross amounts",
                gross_sum,
                gross,
            )
        )
    return issues


def check_tax_ids(invoice: Invoice) -> list[Issue]:
    issues: list[Issue] = []
    for role, party in (("supplier", invoice.supplier), ("buyer", invoice.buyer)):
        if party.tax_id and is_valid_tax_id(party.tax_id) is False:
            issues.append(
                Issue(
                    Rule.INVALID_TAX_ID,
                    Severity.ERROR,
                    f"The {role} tax ID {party.tax_id} has an invalid checksum",
                    f"{role}.tax_id",
                    {"tax_id": party.tax_id},
                )
            )
    return issues


def is_valid_tax_id(tax_id: str) -> bool | None:
    """Checks the checksum of a Russian INN (10/12 digits) or Belarusian UNP (9 digits).

    Returns None for formats it does not know (VAT IDs with a country prefix, etc.).
    """
    digits = re.sub(r"[\s.-]", "", tax_id)
    if not digits.isdigit():
        return None
    match len(digits):
        case 10:
            return _inn_check(digits, (2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(digits[9])
        case 12:
            return _inn_check(digits, (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(
                digits[10]
            ) and _inn_check(digits, (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(digits[11])
        case 9:
            # A remainder of 10 is never issued as a UNP.
            check = _weighted_sum(digits, (29, 23, 19, 17, 13, 7, 5, 3)) % 11
            return check == int(digits[8])
        case _:
            return None


def check_counterparty(supplier: Party, match: CounterpartyMatch | None) -> list[Issue]:
    if match is None:
        if _is_blank(supplier.name) and _is_blank(supplier.tax_id):
            return []  # reported as a missing field
        # The first invoice from a new supplier is checked by a person; approval registers it.
        return [
            Issue(
                Rule.UNKNOWN_COUNTERPARTY,
                Severity.ERROR,
                f"Supplier {supplier.name or supplier.tax_id} is not in the counterparty registry",
                "supplier",
                {"name": supplier.name or "", "tax_id": supplier.tax_id or ""},
            )
        ]
    if match.tax_id_conflict:
        return [
            Issue(
                Rule.COUNTERPARTY_TAX_ID_MISMATCH,
                Severity.ERROR,
                f"Supplier tax ID {supplier.tax_id} differs from {match.tax_id}"
                f" registered for {match.name}",
                "supplier.tax_id",
                {
                    "name": match.name,
                    "expected": match.tax_id or "",
                    "actual": supplier.tax_id or "",
                },
            )
        ]
    if match.method == MatchMethod.FUZZY_NAME:
        # A similar name may be another company; once a person confirms it, it becomes an alias.
        return [
            Issue(
                Rule.COUNTERPARTY_FUZZY_MATCH,
                Severity.ERROR,
                f"Supplier {supplier.name} was matched to {match.name} by a similar name",
                "supplier.name",
                {"name": supplier.name or "", "matched": match.name, "score": str(match.score)},
            )
        ]
    return []


def check_dates(invoice: Invoice, today: date) -> list[Issue]:
    issues: list[Issue] = []
    issued = invoice.issue_date
    if issued is not None:
        if issued > today:
            issues.append(
                Issue(
                    Rule.FUTURE_DATE,
                    Severity.ERROR,
                    f"Issue date {issued} is in the future",
                    "issue_date",
                    {"date": issued.isoformat()},
                )
            )
        elif issued < today - MAX_INVOICE_AGE:
            issues.append(
                Issue(
                    Rule.OLD_DATE,
                    Severity.WARNING,
                    f"Issue date {issued} is more than {MAX_INVOICE_AGE.days} days ago",
                    "issue_date",
                    {"date": issued.isoformat(), "days": str(MAX_INVOICE_AGE.days)},
                )
            )
    due = invoice.due_date
    if issued is not None and due is not None and due < issued:
        issues.append(
            Issue(
                Rule.DUE_BEFORE_ISSUE,
                Severity.WARNING,
                f"Due date {due} is before the issue date {issued}",
                "due_date",
                {"due_date": due.isoformat(), "issue_date": issued.isoformat()},
            )
        )
    return issues


def check_duplicate(key: InvoiceKey, prior: Sequence[PriorInvoice]) -> list[Issue]:
    if key.supplier_key is None or key.number_key is None or key.gross_total is None:
        return []
    for other in prior:
        if (
            other.key.doc_type == key.doc_type
            and other.key.supplier_key == key.supplier_key
            and other.key.number_key == key.number_key
            and other.key.currency == key.currency
            and other.key.gross_total == key.gross_total
        ):
            return [
                Issue(
                    Rule.DUPLICATE,
                    Severity.ERROR,
                    "Same type, supplier, number and total as an existing document",
                    "number",
                    {"document_id": str(other.document_id)},
                )
            ]
    return []


def check_amount_anomaly(gross_total: Decimal | None, history: Sequence[Decimal]) -> list[Issue]:
    if gross_total is None or len(history) < ANOMALY_MIN_HISTORY:
        return []
    median = statistics.median(history)
    if median <= 0 or gross_total <= median * ANOMALY_FACTOR:
        return []
    return [
        Issue(
            Rule.AMOUNT_ANOMALY,
            Severity.ERROR,
            f"Total {gross_total} is more than {ANOMALY_FACTOR}x the supplier's usual {median}",
            "gross_total",
            {"amount": str(gross_total), "median": str(median), "factor": str(ANOMALY_FACTOR)},
        )
    ]


def check_amount_limit(
    currency: str | None, gross_total: Decimal | None, limits: Mapping[str, Decimal]
) -> list[Issue]:
    """Large amounts always go to review; no limits configured means no limit."""
    if not limits or gross_total is None:
        return []
    limit = next(
        (value for code, value in limits.items() if currency and code.upper() == currency), None
    )
    if limit is None:
        # Without a known currency the amount cannot be compared, so a person has to look.
        return [
            Issue(
                Rule.NO_AMOUNT_LIMIT,
                Severity.ERROR,
                f"No auto-approval limit is configured for currency {currency or 'unknown'}",
                "currency",
                {"currency": currency or ""},
            )
        ]
    if gross_total <= limit:
        return []
    return [
        Issue(
            Rule.AMOUNT_ABOVE_LIMIT,
            Severity.ERROR,
            f"Total {gross_total} {currency} is above the auto-approval limit {limit}",
            "gross_total",
            {"amount": str(gross_total), "limit": str(limit), "currency": currency or ""},
        )
    ]


def invoice_key(invoice: Invoice, doc_type: DocType) -> InvoiceKey:
    return InvoiceKey(
        doc_type=doc_type.value,
        supplier_key=supplier_key(invoice.supplier),
        number_key=number_key(invoice.number),
        currency=invoice.currency.upper() if invoice.currency else None,
        gross_total=invoice.gross_total,
    )


def supplier_key(party: Party) -> str | None:
    if party.tax_id:
        tax_id = re.sub(r"[\s.-]", "", party.tax_id).upper()
        if tax_id:
            return f"tax:{tax_id}"
    if party.name:
        name = " ".join(re.sub(r"[^\w\s]", " ", party.name.casefold()).split())
        if name:
            return f"name:{name}"
    return None


def number_key(number: str | None) -> str | None:
    if number is None:
        return None
    key = re.sub(r"[^\w]", "", number).upper()
    return key or None


def _mismatch(rule: Rule, path: str, what: str, expected: Decimal, actual: Decimal) -> Issue:
    return Issue(
        rule,
        Severity.ERROR,
        f"{what} is {_cents(expected)}, the document says {actual}",
        path,
        {"expected": str(_cents(expected)), "actual": str(actual)},
    )


def _is_blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _close(a: Decimal, b: Decimal, tolerance: Decimal) -> bool:
    return abs(a - b) <= tolerance


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _sum_all(values: Iterable[Decimal | None]) -> Decimal | None:
    items = list(values)
    if not items or any(v is None for v in items):
        return None
    return sum((v for v in items if v is not None), Decimal(0))


def _weighted_sum(digits: str, weights: Sequence[int]) -> int:
    return sum(int(d) * w for d, w in zip(digits, weights, strict=False))


def _inn_check(digits: str, weights: Sequence[int]) -> int:
    return _weighted_sum(digits, weights) % 11 % 10
