import re
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Self
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.modules.export.ports import SheetsClient
from app.modules.export.tables import ApprovedRecord, Cell, Table, invoices_table, lines_table
from app.shared.google_sheets import SheetValue

SPREADSHEET_URL = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]+)")
SPREADSHEET_ID = re.compile(r"[A-Za-z0-9_-]{20,200}")
DEFAULT_INVOICES_SHEET = "Invoices"


@dataclass(frozen=True)
class SheetsConfig:
    spreadsheet_id: str
    invoices_sheet: str
    lines_sheet: str | None

    @classmethod
    def from_stored(cls, config: dict[str, Any]) -> Self:
        return cls(
            spreadsheet_id=config["spreadsheet_id"],
            invoices_sheet=config["invoices_sheet"],
            lines_sheet=config.get("lines_sheet"),
        )


def parse_spreadsheet_id(value: str) -> str | None:
    """Accepts a spreadsheet id or any docs.google.com link to the spreadsheet."""
    value = value.strip()
    if match := SPREADSHEET_URL.search(value):
        value = match.group(1)
    return value if SPREADSHEET_ID.fullmatch(value) else None


def a1_range(sheet: str, cells: str) -> str:
    return "'" + sheet.replace("'", "''") + "'!" + cells


def sheet_value(value: Cell) -> SheetValue:
    match value:
        case None:
            return ""
        case Decimal():
            # Sheets stores every number as a double; there is no exact decimal type to keep.
            return float(value)
        case datetime():
            return value.strftime("%Y-%m-%d %H:%M:%S")
        case date():
            return value.isoformat()
        case _:
            return value


async def append_document(
    client: SheetsClient, config: SheetsConfig, record: ApprovedRecord
) -> str:
    """Appends the document's rows unless its id is already in the sheet's first column, which
    makes repeated deliveries harmless. Returns a short summary for the job's stored response."""
    info = await client.get_spreadsheet(config.spreadsheet_id)
    record = replace(record, approved_at=record.approved_at.astimezone(_zone(info.time_zone)))
    tables = [(config.invoices_sheet, invoices_table([record]))]
    if config.lines_sheet:
        tables.append((config.lines_sheet, lines_table([record])))
    results = []
    for sheet, table in tables:
        exists = sheet in info.sheet_titles
        result = await _append_table(
            client, config.spreadsheet_id, sheet, table, record.document_id, exists=exists
        )
        results.append(f"{sheet}: {result}")
    return "; ".join(results)


async def _append_table(
    client: SheetsClient,
    spreadsheet_id: str,
    sheet: str,
    table: Table,
    document_id: UUID,
    *,
    exists: bool,
) -> str:
    if not table.rows:
        return "no rows"
    ids: list[SheetValue] = []
    if exists:
        column = await client.get_values(spreadsheet_id, a1_range(sheet, "A:A"))
        ids = [row[0] for row in column if row]
        if str(document_id) in ids:
            return "already present"
    else:
        await client.add_sheet(spreadsheet_id, sheet)
    rows = [[sheet_value(value) for value in row] for row in table.rows]
    header: list[SheetValue] = [column.title for column in table.columns]
    await client.append_rows(
        spreadsheet_id, a1_range(sheet, "A1"), [header, *rows] if not ids else rows
    )
    return f"{len(rows)} row(s) appended"


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError, ValueError:
        return ZoneInfo("UTC")
