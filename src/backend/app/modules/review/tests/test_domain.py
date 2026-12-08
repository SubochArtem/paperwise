from datetime import date
from decimal import Decimal

from app.modules.review.domain import Correction, clean_strings, diff_fields, flatten


def test_flatten_nested_and_lines() -> None:
    assert flatten(
        {"number": "1", "supplier": {"name": "A"}, "lines": [{"quantity": 2}, {"quantity": 3}]}
    ) == {"number": "1", "supplier.name": "A", "lines[0].quantity": 2, "lines[1].quantity": 3}


def test_equal_documents_have_no_corrections() -> None:
    data = {"number": "1", "gross_total": Decimal("10.00"), "lines": [{"quantity": Decimal(1)}]}
    assert diff_fields(data, data) == []


def test_numerically_equal_amounts_are_not_corrections() -> None:
    assert diff_fields({"gross_total": Decimal("10.00")}, {"gross_total": Decimal("10")}) == []


def test_blank_string_equals_missing() -> None:
    assert diff_fields({"number": None}, {"number": " "}) == []


def test_changed_added_and_removed_fields() -> None:
    old = {
        "number": "INV-1",
        "issue_date": date(2026, 1, 5),
        "supplier": {"name": "Acme", "tax_id": None},
        "lines": [{"description": "Pens", "gross_amount": Decimal("5.50")}],
    }
    new = {
        "number": "INV-1",
        "issue_date": date(2026, 1, 6),
        "supplier": {"name": "Acme", "tax_id": "7707083893"},
        "lines": [],
    }

    assert diff_fields(old, new) == [
        Correction("issue_date", "2026-01-05", "2026-01-06"),
        Correction("lines[0].description", "Pens", None),
        Correction("lines[0].gross_amount", "5.50", None),
        Correction("supplier.tax_id", None, "7707083893"),
    ]


def test_line_paths_sort_numerically() -> None:
    new = {"lines": [{"quantity": Decimal(i)} for i in range(1, 12)]}
    paths = [c.field_path for c in diff_fields({}, new)]
    assert paths[-2:] == ["lines[9].quantity", "lines[10].quantity"]


def test_clean_strings() -> None:
    assert clean_strings({"a": "  x ", "b": "", "c": [{"d": " "}], "e": 1}) == {
        "a": "x",
        "b": None,
        "c": [{"d": None}],
        "e": 1,
    }
