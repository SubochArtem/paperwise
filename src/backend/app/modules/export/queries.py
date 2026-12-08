from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.export.models import ExportTarget


async def get_target_or_404(session: AsyncSession, target_id: UUID) -> ExportTarget:
    target = await session.get(ExportTarget, target_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Export target not found")
    return target
