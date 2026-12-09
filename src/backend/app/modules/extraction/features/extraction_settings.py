from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.models import ExtractionSettings
from app.shared.config import Settings, SettingsDep
from app.shared.db import SessionDep

router = APIRouter(tags=["extraction"])

SETTINGS_ID = 1


class ExtractionSettingsOut(BaseModel):
    supplier_memory: bool


async def supplier_memory_enabled(session: AsyncSession, defaults: Settings) -> bool:
    row = await session.get(ExtractionSettings, SETTINGS_ID)
    return row.supplier_memory if row is not None else defaults.extraction_supplier_memory


@router.get("/extraction/settings")
async def get_extraction_settings(
    session: SessionDep, settings: SettingsDep
) -> ExtractionSettingsOut:
    return ExtractionSettingsOut(supplier_memory=await supplier_memory_enabled(session, settings))


@router.put("/extraction/settings")
async def update_extraction_settings(
    body: ExtractionSettingsOut, session: SessionDep
) -> ExtractionSettingsOut:
    row = await session.get(ExtractionSettings, SETTINGS_ID)
    if row is None:
        session.add(ExtractionSettings(id=SETTINGS_ID, supplier_memory=body.supplier_memory))
    else:
        row.supplier_memory = body.supplier_memory
    await session.commit()
    return body
