from collections.abc import Collection
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.dependencies import CurrentUserDep, current_user
from app.modules.identity.domain import Role
from app.modules.identity.models import User
from app.modules.identity.schemas import CurrentUser

__all__ = ["CurrentUser", "CurrentUserDep", "Role", "active_user_ids", "current_user"]


async def active_user_ids(session: AsyncSession, ids: Collection[UUID]) -> set[UUID]:
    if not ids:
        return set()
    found = await session.scalars(select(User.id).where(User.id.in_(ids), User.is_active))
    return set(found)
