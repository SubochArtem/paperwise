from fastapi import APIRouter

from app.modules.evals.features import get_run, list_runs

router = APIRouter()
router.include_router(list_runs.router)
router.include_router(get_run.router)
