import csv
import io
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from openpyxl import Workbook
from openpyxl.cell import Cell as XlsxCell
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet._write_only import WriteOnlyWorksheet

from app.modules.extraction.public import Invoice

type Cell = str | int | bool | Decimal | date | datetime | None

# Spreadsheet apps evaluate text starting with these characters as formulas.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class ColumnKind(StrEnum):
    TEXT = "text"
    AMOUNT = "amount"
    NUMBER = "number"
    DATE = "date"
    DATETIME = "datetime"
    FLAG = "flag"


NUMBER_FORMATS = {
    ColumnKind.AMOUNT: "#,##0.00",
    ColumnKind.DATE: "yyyy-mm-dd",
    ColumnKind.DATETIME: "yyyy-mm-dd hh:mm",
}


@dataclass(frozen=True)
class Column:
    title: str
    kind: ColumnKind = ColumnKind.TEXT
    width: int = 14


@dataclass(frozen=True)
class Table:
    name: str
    columns: Sequence[Column]
    rows: Sequence[Sequence[Cell]]


@dataclass(frozen=True)
class ApprovedRecord:
    document_id: UUID
    filename: str
    # Already converted to the time zone the user asked for.
    approved_at: datetime
    auto_approved: bool
    counterparty: str | None
    invoice: Invoice


INVOICE_COLUMNS = (
    Column("Document ID", width=38),
    Column("File", width=30),
    Column("Approved at", ColumnKind.DATETIME, 17),
    Column("Auto-approved", ColumnKind.FLAG),
    Column("Number"),
    Column("Issue date", ColumnKind.DATE, 12),
    Column("Due date", ColumnKind.DATE, 12),
    Column("Currency", width=9),
    Column("Supplier", width=30),
    Column("Supplier tax ID"),
    Column("Counterparty", width=30),
    Column("Buyer", width=30),
    Column("Buyer tax ID"),
    Column("Net total", ColumnKind.AMOUNT),
    Column("VAT total", ColumnKind.AMOUNT),
    Column("Gross total", ColumnKind.AMOUNT),
    Column("Lines", ColumnKind.NUMBER, 7),
)

LINE_COLUMNS = (
    Column("Document ID", width=38),
    Column("Number"),
    Column("Supplier", width=30),
    Column("Currency", width=9),
    Column("Line", ColumnKind.NUMBER, 7),
    Column("Description", width=40),
    Column("Quantity", ColumnKind.NUMBER, 10),
    Column("Unit", width=8),
    Column("Unit price", ColumnKind.AMOUNT),
    Column("Net amount", ColumnKind.AMOUNT),
    Column("VAT rate, %", ColumnKind.NUMBER, 10),
    Column("VAT amount", ColumnKind.AMOUNT),
    Column("Gross amount", ColumnKind.AMOUNT),
)


def invoices_table(records: Sequence[ApprovedRecord]) -> Table:
    rows = [
        (
            str(record.document_id),
            record.filename,
            record.approved_at,
            record.auto_approved,
            (invoice := record.invoice).number,
            invoice.issue_date,
            invoice.due_date,
            invoice.currency,
            invoice.supplier.name,
            invoice.supplier.tax_id,
            record.counterparty,
            invoice.buyer.name,
            invoice.buyer.tax_id,
            invoice.net_total,
            invoice.vat_total,
            invoice.gross_total,
            len(invoice.lines),
        )
        for record in records
    ]
    return Table("Invoices", INVOICE_COLUMNS, rows)


def lines_table(records: Sequence[ApprovedRecord]) -> Table:
    rows = [
        (
            str(record.document_id),
            record.invoice.number,
            record.invoice.supplier.name,
            record.invoice.currency,
            position,
            line.description,
            line.quantity,
            line.unit,
            line.unit_price,
            line.net_amount,
            line.vat_rate,
            line.vat_amount,
            line.gross_amount,
        )
        for record in records
        for position, line in enumerate(record.invoice.lines, start=1)
    ]
    return Table("Lines", LINE_COLUMNS, rows)


def to_csv(table: Table) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(column.title for column in table.columns)
    writer.writerows([_csv_value(value) for value in row] for row in table.rows)
    # The BOM makes Excel read the file as UTF-8 (Cyrillic names).
    return buffer.getvalue().encode("utf-8-sig")


def _csv_value(value: Cell) -> str:
    match value:
        case None:
            text = ""
        case bool():
            text = "true" if value else "false"
        case Decimal():
            text = format(value, "f")
        case datetime():
            text = value.isoformat(timespec="seconds")
        case date():
            text = value.isoformat()
        case str():
            text = _defuse(value)
        case _:
            text = str(value)
    return text


def _defuse(text: str) -> str:
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def to_xlsx(tables: Sequence[Table]) -> bytes:
    workbook = Workbook(write_only=True)
    for table in tables:
        sheet = workbook.create_sheet(table.name)
        # Write-only sheets need layout settings before the first row.
        sheet.freeze_panes = "A2"
        for index, column in enumerate(table.columns, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = column.width
        sheet.append([_header_cell(sheet, column.title) for column in table.columns])
        for row in table.rows:
            sheet.append(
                [
                    _xlsx_cell(sheet, column, value)
                    for column, value in zip(table.columns, row, strict=True)
                ]
            )
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


HEADER_FONT = Font(bold=True)


def _header_cell(sheet: WriteOnlyWorksheet, title: str) -> XlsxCell:
    cell = WriteOnlyCell(sheet, value=title)
    cell.font = HEADER_FONT
    return cell


def _xlsx_cell(sheet: WriteOnlyWorksheet, column: Column, value: Cell) -> XlsxCell:
    if isinstance(value, datetime):
        value = value.replace(tzinfo=None)
    cell = WriteOnlyCell(sheet)
    cell.value = value
    if isinstance(value, str):
        # openpyxl stores text starting with "=" as a formula; extracted text is untrusted.
        cell.data_type = "s"
    if number_format := NUMBER_FORMATS.get(column.kind):
        cell.number_format = number_format
    return cell
