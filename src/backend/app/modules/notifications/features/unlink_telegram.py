from fastapi import APIRouter, status
from sqlalchemy import delete

from app.modules.identity.public import CurrentUserDep
from app.modules.notifications.models import TelegramLink
from app.shared.db import SessionDep

router = APIRouter(tags=["notifications"])


@router.delete("/telegram/link", status_code=status.HTTP_204_NO_CONTENT)
async def unlink_telegram(session: SessionDep, user: CurrentUserDep) -> None:
    await session.execute(delete(TelegramLink).where(TelegramLink.user_id == user.id))
    await session.commit()
