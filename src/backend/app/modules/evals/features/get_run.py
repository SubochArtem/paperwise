from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.modules.evals.models import EvalResult, EvalRun
from app.modules.evals.schemas import EvalResultOut, EvalRunDetail, EvalRunOut
from app.shared.db import SessionDep

router = APIRouter(tags=["evals"])


@router.get(
    "/evals/runs/{run_id:uuid}",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Eval run not found"}},
)
async def get_eval_run(run_id: UUID, session: SessionDep) -> EvalRunDetail:
    run = await session.get(EvalRun, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Eval run not found")
    results = await session.scalars(
        select(EvalResult).where(EvalResult.run_id == run_id).order_by(EvalResult.sample_id)
    )
    return EvalRunDetail(
        **EvalRunOut.model_validate(run, from_attributes=True).model_dump(),
        results=[EvalResultOut.model_validate(r, from_attributes=True) for r in results],
    )
