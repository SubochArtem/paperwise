from fastapi import APIRouter

from app.modules.extraction.features import rerun_extraction

router = APIRouter()
router.include_router(rerun_extraction.router)
