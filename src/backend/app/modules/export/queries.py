from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.export.models import ExportTarget
from app.modules.export.schemas import ExportTargetIn, WebhookConfigIn
from app.shared.config import Settings
from app.shared.network import is_private_host

WEBHOOK_URL_NOT_PUBLIC = "webhook_url_not_public"


async def get_target_or_404(session: AsyncSession, target_id: UUID) -> ExportTarget:
    target = await session.get(ExportTarget, target_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Export target not found")
    return target


def ensure_public_webhook(body: ExportTargetIn, settings: Settings) -> None:
    config = body.config
    if settings.webhook_allow_private_networks or not isinstance(config, WebhookConfigIn):
        return
    if config.url.host is None or is_private_host(config.url.host):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, WEBHOOK_URL_NOT_PUBLIC)
