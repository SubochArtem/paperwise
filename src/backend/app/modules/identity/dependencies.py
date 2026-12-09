from datetime import timedelta
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, Request, Response, status

from app.modules.identity.domain import Role, TokenSettings, issue_token, read_token
from app.modules.identity.models import User
from app.modules.identity.ports import GoogleSignIn
from app.modules.identity.schemas import CurrentUser
from app.shared.config import Settings, SettingsDep
from app.shared.db import SessionDep

SESSION_COOKIE = "paperwise_session"


def token_settings(settings: Settings) -> TokenSettings:
    return TokenSettings(
        secret=settings.auth_secret, ttl=timedelta(minutes=settings.auth_token_ttl_minutes)
    )


def set_session_cookie(response: Response, user_id: UUID, settings: Settings) -> None:
    tokens = token_settings(settings)
    response.set_cookie(
        SESSION_COOKIE,
        issue_token(user_id, tokens),
        max_age=int(tokens.ttl.total_seconds()),
        path="/api",
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
    )


async def load_current_user(
    session: SessionDep,
    settings: SettingsDep,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE, include_in_schema=False)] = None,
) -> User:
    user_id = read_token(token, token_settings(settings)) if token else None
    user = await session.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    return user


async def current_user(user: Annotated[User, Depends(load_current_user)]) -> CurrentUser:
    return CurrentUser.from_model(user)


CurrentUserDep = Annotated[CurrentUser, Depends(current_user)]


async def require_staff(user: CurrentUserDep) -> CurrentUser:
    if user.role == Role.DEMO:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not available in the demo")
    return user


STAFF_ONLY: dict[int | str, dict[str, Any]] = {
    status.HTTP_403_FORBIDDEN: {"description": "Not available to demo users"}
}
UserModelDep = Annotated[User, Depends(load_current_user)]


def get_google_sign_in(request: Request) -> GoogleSignIn | None:
    return cast(GoogleSignIn | None, getattr(request.app.state, "google_sign_in", None))


GoogleSignInDep = Annotated[GoogleSignIn | None, Depends(get_google_sign_in)]
