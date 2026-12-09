from fastapi import APIRouter, Depends

from app.modules.extraction.features import extraction_settings, get_extraction, rerun_extraction
from app.modules.identity.public import STAFF_ONLY, require_staff

router = APIRouter()
router.include_router(get_extraction.router)
router.include_router(rerun_extraction.router)
router.include_router(
    extraction_settings.router, dependencies=[Depends(require_staff)], responses=STAFF_ONLY
)
