from collections.abc import Collection
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.dependencies import CurrentUserDep, current_user
from app.modules.identity.domain import Role, has_document_quota
from app.modules.identity.models import User
from app.modules.identity.schemas import CurrentUser

__all__ = [
    "CurrentUser",
    "CurrentUserDep",
    "DocumentQuotaExceededError",
    "Role",
    "active_user_ids",
    "current_user",
    "use_document_quota",
]


class DocumentQuotaExceededError(Exception):
    pass


async def active_user_ids(session: AsyncSession, ids: Collection[UUID]) -> set[UUID]:
    if not ids:
        return set()
    found = await session.scalars(select(User.id).where(User.id.in_(ids), User.is_active))
    return set(found)


async def use_document_quota(session: AsyncSession, user: CurrentUser, limit: int) -> None:
    """Counts a new document of a limited user; raises DocumentQuotaExceededError at the limit.

    Does not commit: the count is kept only if the caller commits the new document with it.
    """
    if not has_document_quota(user.role):
        return
    counted = await session.scalar(
        update(User)
        .where(User.id == user.id, User.documents_uploaded < limit)
        .values(documents_uploaded=User.documents_uploaded + 1)
        .returning(User.id)
    )
    if counted is None:
        raise DocumentQuotaExceededError
