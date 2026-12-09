from typing import Annotated

import structlog
from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from app.modules.identity.dependencies import set_session_cookie
from app.modules.identity.domain import normalize_email
from app.modules.identity.models import User
from app.modules.identity.passwords import verify_password
from app.modules.identity.schemas import Me
from app.shared.config import SettingsDep
from app.shared.db import SessionDep

router = APIRouter(tags=["identity"])
logger = structlog.get_logger(__name__)


class LoginRequest(BaseModel):
    email: Annotated[str, StringConstraints(min_length=1, max_length=320)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=1000)]


@router.post(
    "/auth/login",
    responses={status.HTTP_401_UNAUTHORIZED: {"description": "Wrong email or password"}},
)
async def login(
    body: LoginRequest, response: Response, session: SessionDep, settings: SettingsDep
) -> Me:
    email = normalize_email(body.email)
    user = await session.scalar(select(User).where(User.email == email))
    password_ok = await verify_password(user.password_hash if user else None, body.password)
    if user is None or not user.is_active or not password_ok:
        logger.info("login_failed", email=email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")

    set_session_cookie(response, user.id, settings)
    logger.info("login_succeeded", user_id=str(user.id))
    return Me.build(user, settings.demo_document_quota)
