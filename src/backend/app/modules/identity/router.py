from fastapi import APIRouter

from app.modules.identity.features import get_me, google_sign_in, login, logout

router = APIRouter()
router.include_router(login.router)
router.include_router(logout.router)
router.include_router(get_me.router)
router.include_router(google_sign_in.router)
