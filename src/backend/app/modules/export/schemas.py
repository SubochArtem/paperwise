from datetime import datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    AnyHttpUrl,
    BaseModel,
    Field,
    StringConstraints,
    UrlConstraints,
    model_validator,
)

from app.modules.export.domain import JobStatus, TargetKind
from app.modules.export.models import ExportTarget
from app.modules.export.sheets import DEFAULT_INVOICES_SHEET, parse_spreadsheet_id
from app.shared.crypto import get_cipher

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
WebhookUrl = Annotated[AnyHttpUrl, UrlConstraints(max_length=2000)]
Secret = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
SheetTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def _spreadsheet_id(value: str) -> str:
    spreadsheet_id = parse_spreadsheet_id(value)
    if spreadsheet_id is None:
        raise ValueError("Expected a Google Sheets link or spreadsheet id")
    return spreadsheet_id


SpreadsheetId = Annotated[str, StringConstraints(max_length=2000), AfterValidator(_spreadsheet_id)]


class WebhookConfigIn(BaseModel):
    kind: Literal[TargetKind.WEBHOOK]
    url: WebhookUrl
    # Write-only. Omitted on update: keep the stored secret; null or blank: remove it.
    secret: Secret | None = None

    def to_stored(self, current: dict[str, Any] | None = None) -> dict[str, Any]:
        if "secret" in self.model_fields_set:
            secret = get_cipher().encrypt(self.secret) if self.secret else None
        else:
            secret = (current or {}).get("secret")
        return {"url": str(self.url), "secret": secret}


class WebhookConfigOut(BaseModel):
    kind: Literal[TargetKind.WEBHOOK]
    url: str
    has_secret: bool


class GoogleSheetsConfigIn(BaseModel):
    kind: Literal[TargetKind.GOOGLE_SHEETS]
    # A spreadsheet link is accepted too; the id is stored.
    spreadsheet_id: SpreadsheetId
    invoices_sheet: SheetTitle = DEFAULT_INVOICES_SHEET
    # Null: line items are not exported.
    lines_sheet: SheetTitle | None = None

    @model_validator(mode="after")
    def _distinct_sheets(self) -> Self:
        if self.lines_sheet == self.invoices_sheet:
            raise ValueError("Invoices and lines need different sheets")
        return self

    def to_stored(self, current: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.model_dump(exclude={"kind"})


class GoogleSheetsConfigOut(BaseModel):
    kind: Literal[TargetKind.GOOGLE_SHEETS]
    spreadsheet_id: str
    invoices_sheet: str
    lines_sheet: str | None


TargetConfigIn = Annotated[WebhookConfigIn | GoogleSheetsConfigIn, Field(discriminator="kind")]
TargetConfigOut = Annotated[WebhookConfigOut | GoogleSheetsConfigOut, Field(discriminator="kind")]


class ExportTargetIn(BaseModel):
    name: Name
    enabled: bool = True
    config: TargetConfigIn


class ExportTargetOut(BaseModel):
    id: UUID
    name: str
    enabled: bool
    config: TargetConfigOut
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, target: ExportTarget) -> Self:
        return cls(
            id=target.id,
            name=target.name,
            enabled=target.enabled,
            config=_config_out(target),
            created_at=target.created_at,
            updated_at=target.updated_at,
        )


def _config_out(target: ExportTarget) -> WebhookConfigOut | GoogleSheetsConfigOut:
    config = target.config
    if target.kind == TargetKind.GOOGLE_SHEETS:
        return GoogleSheetsConfigOut(
            kind=TargetKind.GOOGLE_SHEETS,
            spreadsheet_id=config["spreadsheet_id"],
            invoices_sheet=config["invoices_sheet"],
            lines_sheet=config.get("lines_sheet"),
        )
    return WebhookConfigOut(
        kind=TargetKind.WEBHOOK, url=config["url"], has_secret=bool(config.get("secret"))
    )


class GoogleSheetsAccount(BaseModel):
    # Null when the service account is not configured.
    email: str | None


class ExportJobOut(BaseModel):
    id: UUID
    document_id: UUID
    filename: str | None
    target_id: UUID
    target_name: str
    status: JobStatus
    attempts: int
    response_status: int | None
    error: str | None
    created_at: datetime
    completed_at: datetime | None


class ExportJobList(BaseModel):
    items: list[ExportJobOut]
    total: int
