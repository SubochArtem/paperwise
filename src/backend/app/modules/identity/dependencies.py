from datetime import timedelta
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status

from app.modules.identity.domain import TokenSettings, read_token
from app.modules.identity.models import User
from app.modules.identity.schemas import CurrentUser
from app.shared.config import Settings, SettingsDep
from app.shared.db import SessionDep

SESSION_COOKIE = "paperwise_session"


def token_settings(settings: Settings) -> TokenSettings:
    return TokenSettings(
        secret=settings.auth_secret, ttl=timedelta(minutes=settings.auth_token_ttl_minutes)
    )


async def current_user(
    session: SessionDep,
    settings: SettingsDep,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE, include_in_schema=False)] = None,
) -> CurrentUser:
    user_id = read_token(token, token_settings(settings)) if token else None
    user = await session.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    return CurrentUser.from_model(user)


CurrentUserDep = Annotated[CurrentUser, Depends(current_user)]
