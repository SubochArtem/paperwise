from fastapi import APIRouter

from app.modules.identity.public import CurrentUserDep
from app.modules.notifications.models import TelegramLink
from app.modules.notifications.schemas import TelegramLinkInfo, TelegramStatus
from app.shared.config import SettingsDep
from app.shared.db import SessionDep

router = APIRouter(tags=["notifications"])


@router.get("/telegram")
async def get_telegram_status(
    session: SessionDep, settings: SettingsDep, user: CurrentUserDep
) -> TelegramStatus:
    link = await session.get(TelegramLink, user.id)
    return TelegramStatus(
        enabled=settings.telegram_enabled,
        bot_username=settings.telegram_bot_username,
        link=TelegramLinkInfo(username=link.username, linked_at=link.linked_at) if link else None,
    )
