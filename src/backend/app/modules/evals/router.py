from fastapi import APIRouter, Depends

from app.modules.evals.features import get_run, list_runs
from app.modules.identity.public import STAFF_ONLY, require_staff

router = APIRouter(dependencies=[Depends(require_staff)], responses=STAFF_ONLY)
router.include_router(list_runs.router)
router.include_router(get_run.router)
