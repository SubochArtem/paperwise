from fastapi import APIRouter

from app.modules.analytics.features import get_summary

router = APIRouter()
router.include_router(get_summary.router)
