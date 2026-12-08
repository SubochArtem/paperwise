from fastapi import APIRouter, status

from app.modules.export.models import ExportTarget
from app.modules.export.schemas import ExportTargetIn, ExportTargetOut
from app.shared.db import SessionDep

router = APIRouter(tags=["export"])


@router.post("/export-targets", status_code=status.HTTP_201_CREATED)
async def create_export_target(body: ExportTargetIn, session: SessionDep) -> ExportTargetOut:
    target = ExportTarget(
        name=body.name,
        kind=body.config.kind,
        config=body.config.to_stored(),
        enabled=body.enabled,
    )
    session.add(target)
    await session.commit()
    await session.refresh(target)
    return ExportTargetOut.from_model(target)
