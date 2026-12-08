from dataclasses import dataclass

type SheetValue = str | int | float | bool

RETRYABLE_STATUS = frozenset({408, 425, 429})
FIRST_SERVER_ERROR = 500


@dataclass(frozen=True)
class SpreadsheetInfo:
    time_zone: str
    sheet_titles: list[str]


class SheetsApiError(Exception):
    """A failed Sheets API call; `status_code` is None when no HTTP response was received."""

    def __init__(self, status_code: int | None, message: str) -> None:
        super().__init__(f"HTTP {status_code}: {message}" if status_code else message)
        self.status_code = status_code
        self.message = message

    @property
    def retryable(self) -> bool:
        code = self.status_code
        return code is None or code in RETRYABLE_STATUS or code >= FIRST_SERVER_ERROR
