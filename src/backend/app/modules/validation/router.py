from fastapi import APIRouter

from app.modules.validation.features import get_issues

router = APIRouter()
router.include_router(get_issues.router)
