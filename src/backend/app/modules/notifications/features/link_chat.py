from datetime import datetime

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity import public as identity
from app.modules.notifications import domain
from app.modules.notifications.models import TelegramLink, TelegramLinkCode

logger = structlog.get_logger(__name__)


async def link_chat(
    session: AsyncSession,
    code: str,
    *,
    chat_id: int,
    username: str | None,
    language_code: str | None,
    now: datetime,
) -> bool:
    """Links the chat to the user who created the code; returns False if the code is not valid.

    A chat belongs to one user and a user has one chat, so older links of either are replaced.
    """
    if not domain.is_link_code(code):
        return False
    # Deleting the code claims it, so a code works once even if opened twice at the same time.
    user_id = await session.scalar(
        delete(TelegramLinkCode)
        .where(TelegramLinkCode.code == code, TelegramLinkCode.expires_at > now)
        .returning(TelegramLinkCode.user_id)
    )
    if user_id is None or user_id not in await identity.active_user_ids(session, [user_id]):
        await session.commit()
        return False
    await session.execute(
        delete(TelegramLink).where(
            (TelegramLink.user_id == user_id) | (TelegramLink.chat_id == chat_id)
        )
    )
    session.add(
        TelegramLink(
            user_id=user_id,
            chat_id=chat_id,
            username=username,
            language=domain.language_from_code(language_code),
        )
    )
    await session.commit()
    logger.info("telegram_chat_linked", user_id=str(user_id))
    return True


async def find_active_link(session: AsyncSession, chat_id: int) -> TelegramLink | None:
    link = await session.scalar(select(TelegramLink).where(TelegramLink.chat_id == chat_id))
    if link is None or link.user_id not in await identity.active_user_ids(session, [link.user_id]):
        return None
    return link
