from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid7

import pytest

from app.modules.export.sheets import (
    SheetsConfig,
    a1_range,
    append_document,
    parse_spreadsheet_id,
    sheet_value,
)
from app.modules.export.tables import INVOICE_COLUMNS, LINE_COLUMNS, ApprovedRecord
from app.modules.export.tests.fakes import FakeSheetsClient
from app.modules.extraction.public import Invoice

SPREADSHEET_ID = "1O39q-pTf5B1V_PpIRw96kodz6MA17-XzON5QgX5qWyc"
CONFIG = SheetsConfig(spreadsheet_id=SPREADSHEET_ID, invoices_sheet="Invoices", lines_sheet=None)
WITH_LINES = SheetsConfig(
    spreadsheet_id=SPREADSHEET_ID, invoices_sheet="Invoices", lines_sheet="Lines"
)


def record(**invoice: object) -> ApprovedRecord:
    return ApprovedRecord(
        document_id=uuid7(),
        filename="счёт.pdf",
        approved_at=datetime(2026, 12, 1, 21, 30, tzinfo=UTC),
        auto_approved=False,
        counterparty="ООО Ромашка",
        invoice=Invoice.model_validate(
            {"number": "=1+1", "currency": "RUB", "gross_total": "1200.50"} | invoice
        ),
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (SPREADSHEET_ID, SPREADSHEET_ID),
        (f"  {SPREADSHEET_ID} ", SPREADSHEET_ID),
        (f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit#gid=0", SPREADSHEET_ID),
        ("https://docs.google.com/spreadsheets/d/short/edit", None),
        ("not an id", None),
        ("", None),
    ],
)
def test_parse_spreadsheet_id(value: str, expected: str | None) -> None:
    assert parse_spreadsheet_id(value) == expected


def test_a1_range_quotes_the_sheet() -> None:
    assert a1_range("Счета", "A:A") == "'Счета'!A:A"
    assert a1_range("Bob's", "A1") == "'Bob''s'!A1"


def test_sheet_values() -> None:
    assert sheet_value(None) == ""
    assert sheet_value(Decimal("1200.50")) == 1200.5
    assert sheet_value(date(2026, 12, 1)) == "2026-12-01"
    assert sheet_value(datetime(2026, 12, 1, 9, 5)) == "2026-12-01 09:05:00"
    assert sheet_value(True) is True
    assert sheet_value(3) == 3
    assert sheet_value("=1+1") == "=1+1"


async def test_creates_missing_sheet_with_header() -> None:
    client = FakeSheetsClient(time_zone="Europe/Minsk")
    item = record()

    summary = await append_document(client, CONFIG, item)

    assert summary == "Invoices: 1 row(s) appended"
    header, row = client.sheets["Invoices"]
    assert header == [column.title for column in INVOICE_COLUMNS]
    assert row[:5] == [str(item.document_id), "счёт.pdf", "2026-12-02 00:30:00", False, "=1+1"]
    assert row[10] == "ООО Ромашка"
    assert row[15] == 1200.5
    assert row[13] == ""


async def test_appends_to_existing_sheet_without_header() -> None:
    client = FakeSheetsClient()
    client.sheets["Invoices"] = [["Document ID"], ["other"]]

    await append_document(client, CONFIG, record())

    assert len(client.sheets["Invoices"]) == 3


async def test_writes_header_to_empty_existing_sheet() -> None:
    client = FakeSheetsClient()
    client.sheets["Invoices"] = []

    await append_document(client, CONFIG, record())

    assert client.sheets["Invoices"][0][0] == "Document ID"
    assert "add_sheet Invoices" not in client.calls


async def test_skips_document_already_in_the_sheet() -> None:
    client = FakeSheetsClient()
    item = record()
    await append_document(client, CONFIG, item)

    summary = await append_document(client, CONFIG, item)

    assert summary == "Invoices: already present"
    assert len(client.sheets["Invoices"]) == 2


async def test_exports_lines_to_their_own_sheet() -> None:
    client = FakeSheetsClient()
    lines = [
        {"description": "Бумага", "quantity": "2", "unit_price": "100", "gross_amount": "240"},
        {"description": "Ручки", "quantity": "10", "unit_price": "5", "gross_amount": "60"},
    ]

    summary = await append_document(client, WITH_LINES, record(lines=lines))

    assert summary == "Invoices: 1 row(s) appended; Lines: 2 row(s) appended"
    header, first, second = client.sheets["Lines"]
    assert header == [column.title for column in LINE_COLUMNS]
    assert (first[4], first[5], first[6], first[12]) == (1, "Бумага", 2.0, 240.0)
    assert second[5] == "Ручки"


async def test_invoice_without_lines_leaves_lines_sheet_alone() -> None:
    client = FakeSheetsClient()

    summary = await append_document(client, WITH_LINES, record())

    assert summary == "Invoices: 1 row(s) appended; Lines: no rows"
    assert "Lines" not in client.sheets


async def test_unknown_time_zone_falls_back_to_utc() -> None:
    client = FakeSheetsClient(time_zone="Mars/Olympus")

    await append_document(client, CONFIG, record())

    assert client.sheets["Invoices"][1][2] == "2026-12-01 21:30:00"
