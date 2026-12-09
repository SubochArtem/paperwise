from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from uuid import UUID

import jwt

TOKEN_ALGORITHM = "HS256"


class Role(StrEnum):
    ADMIN = "admin"
    REVIEWER = "reviewer"
    DEMO = "demo"


def has_document_quota(role: Role) -> bool:
    return role == Role.DEMO


def safe_redirect(target: str | None) -> str:
    """Only same-origin paths, so a crafted redirect cannot send the user to another site."""
    if target and target.startswith("/") and not target.startswith(("//", "/\\")):
        return target
    return "/"


def normalize_email(email: str) -> str:
    return email.strip().lower()


@dataclass(frozen=True)
class TokenSettings:
    secret: str
    ttl: timedelta


def issue_token(user_id: UUID, settings: TokenSettings, now: datetime | None = None) -> str:
    issued_at = now or datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": issued_at, "exp": issued_at + settings.ttl}
    return jwt.encode(claims, settings.secret, algorithm=TOKEN_ALGORITHM)


def read_token(token: str, settings: TokenSettings) -> UUID | None:
    try:
        claims = jwt.decode(
            token,
            settings.secret,
            algorithms=[TOKEN_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return UUID(claims["sub"])
    except jwt.InvalidTokenError, ValueError:
        return None
