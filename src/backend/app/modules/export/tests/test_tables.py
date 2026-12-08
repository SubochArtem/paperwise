import csv
import io
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid7

from openpyxl import load_workbook

from app.modules.export.tables import (
    INVOICE_COLUMNS,
    LINE_COLUMNS,
    ApprovedRecord,
    invoices_table,
    lines_table,
    to_csv,
    to_xlsx,
)
from app.modules.extraction.public import Invoice

INVOICE = Invoice.model_validate(
    {
        "number": "INV-7",
        "issue_date": "2026-11-02",
        "currency": "RUB",
        "supplier": {"name": '=HYPERLINK("http://evil")', "tax_id": "7707083893"},
        "buyer": {"name": "ООО Покупатель"},
        "lines": [
            {"description": "Бумага", "quantity": "2", "unit_price": "500.00", "vat_rate": "20%"},
            {"description": "Доставка", "gross_amount": "200.50"},
        ],
        "net_total": "1000.00",
        "vat_total": "200.00",
        "gross_total": "1200.50",
    }
)
RECORD = ApprovedRecord(
    document_id=uuid7(),
    filename="invoice.pdf",
    approved_at=datetime(2026, 11, 3, 9, 30, tzinfo=UTC),
    auto_approved=False,
    counterparty="Бумажный двор",
    invoice=INVOICE,
)


def test_invoices_table_has_one_row_per_document() -> None:
    table = invoices_table([RECORD, RECORD])

    assert len(table.rows) == 2
    row = dict(zip((column.title for column in INVOICE_COLUMNS), table.rows[0], strict=True))
    assert row["Number"] == "INV-7"
    assert row["Issue date"] == date(2026, 11, 2)
    assert row["Counterparty"] == "Бумажный двор"
    assert row["Gross total"] == Decimal("1200.50")
    assert row["Lines"] == 2


def test_lines_table_numbers_lines_per_document() -> None:
    empty = ApprovedRecord(**{**RECORD.__dict__, "invoice": Invoice()})

    table = lines_table([RECORD, empty])

    assert [row[4] for row in table.rows] == [1, 2]
    first = dict(zip((column.title for column in LINE_COLUMNS), table.rows[0], strict=True))
    assert first["Description"] == "Бумага"
    assert first["VAT rate, %"] == Decimal(20)


def test_csv_is_excel_friendly_and_defuses_formulas() -> None:
    content = to_csv(invoices_table([RECORD]))

    assert content.startswith(b"\xef\xbb\xbf")
    header, row = list(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
    values = dict(zip(header, row, strict=True))
    assert values["Supplier"] == '\'=HYPERLINK("http://evil")'
    assert values["Approved at"] == "2026-11-03T09:30:00+00:00"
    assert values["Auto-approved"] == "false"
    assert values["Gross total"] == "1200.50"
    assert values["Due date"] == ""


def test_csv_writes_decimals_without_exponent() -> None:
    record = ApprovedRecord(**{**RECORD.__dict__, "invoice": Invoice(gross_total=Decimal("1E+3"))})

    content = to_csv(invoices_table([record])).decode("utf-8-sig")

    assert ",1000," in content


def test_xlsx_has_typed_cells_and_no_formulas() -> None:
    content = to_xlsx([invoices_table([RECORD]), lines_table([RECORD])])

    workbook = load_workbook(io.BytesIO(content))
    assert workbook.sheetnames == ["Invoices", "Lines"]
    invoices = workbook["Invoices"]
    header = [cell.value for cell in invoices[1]]
    row = dict(zip(header, (cell for cell in invoices[2]), strict=True))
    assert row["Supplier"].value == '=HYPERLINK("http://evil")'
    assert row["Supplier"].data_type == "s"
    assert row["Approved at"].value == datetime(2026, 11, 3, 9, 30)
    assert row["Gross total"].value == 1200.5
    assert row["Gross total"].number_format == "#,##0.00"
    assert invoices.freeze_panes == "A2"
    assert workbook["Lines"].max_row == 3
