from collections.abc import Sequence
from typing import Protocol

from app.shared.google_sheets import SheetValue, SpreadsheetInfo
from app.shared.webhook import WebhookRequest, WebhookResponse


class WebhookClient(Protocol):
    async def post(self, request: WebhookRequest) -> WebhookResponse:
        """Sends the request once, without following redirects. Raises `WebhookError`."""
        ...


class SheetsClient(Protocol):
    """Google Sheets API calls; each raises `SheetsApiError`."""

    @property
    def service_account_email(self) -> str: ...

    async def get_spreadsheet(self, spreadsheet_id: str) -> SpreadsheetInfo: ...

    async def add_sheet(self, spreadsheet_id: str, title: str) -> None: ...

    async def get_values(self, spreadsheet_id: str, cell_range: str) -> list[list[SheetValue]]: ...

    async def append_rows(
        self, spreadsheet_id: str, cell_range: str, rows: Sequence[Sequence[SheetValue]]
    ) -> None: ...
