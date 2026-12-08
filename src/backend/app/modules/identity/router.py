from fastapi import APIRouter

from app.modules.identity.features import get_me, login, logout

router = APIRouter()
router.include_router(login.router)
router.include_router(logout.router)
router.include_router(get_me.router)
