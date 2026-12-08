from fastapi import APIRouter

from app.modules.extraction.features import get_extraction, rerun_extraction

router = APIRouter()
router.include_router(get_extraction.router)
router.include_router(rerun_extraction.router)
