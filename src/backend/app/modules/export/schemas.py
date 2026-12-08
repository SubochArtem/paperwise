from datetime import datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, StringConstraints, UrlConstraints

from app.modules.export.domain import JobStatus, TargetKind
from app.modules.export.models import ExportTarget

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
WebhookUrl = Annotated[AnyHttpUrl, UrlConstraints(max_length=2000)]
Secret = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class WebhookConfigIn(BaseModel):
    kind: Literal[TargetKind.WEBHOOK] = TargetKind.WEBHOOK
    url: WebhookUrl
    # Write-only. Omitted on update: keep the stored secret; null or blank: remove it.
    secret: Secret | None = None

    def to_stored(self, current: dict[str, Any] | None = None) -> dict[str, Any]:
        secret = self.secret if "secret" in self.model_fields_set else (current or {}).get("secret")
        return {"url": str(self.url), "secret": secret or None}


class WebhookConfigOut(BaseModel):
    kind: Literal[TargetKind.WEBHOOK] = TargetKind.WEBHOOK
    url: str
    has_secret: bool


class ExportTargetIn(BaseModel):
    name: Name
    enabled: bool = True
    config: WebhookConfigIn


class ExportTargetOut(BaseModel):
    id: UUID
    name: str
    enabled: bool
    config: WebhookConfigOut
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, target: ExportTarget) -> Self:
        return cls(
            id=target.id,
            name=target.name,
            enabled=target.enabled,
            config=WebhookConfigOut(
                url=target.config["url"], has_secret=bool(target.config.get("secret"))
            ),
            created_at=target.created_at,
            updated_at=target.updated_at,
        )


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
