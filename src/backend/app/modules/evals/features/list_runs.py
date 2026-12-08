from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.modules.evals.models import EvalRun
from app.modules.evals.schemas import EvalRunOut
from app.shared.db import SessionDep

router = APIRouter(tags=["evals"])


class EvalRunList(BaseModel):
    items: list[EvalRunOut]
    total: int


@router.get("/evals/runs")
async def list_eval_runs(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EvalRunList:
    runs = await session.scalars(
        select(EvalRun)
        .order_by(EvalRun.started_at.desc(), EvalRun.id.desc())
        .limit(limit)
        .offset(offset)
    )
    total = await session.scalar(select(func.count()).select_from(EvalRun))
    return EvalRunList(
        items=[EvalRunOut.model_validate(run, from_attributes=True) for run in runs],
        total=total or 0,
    )
