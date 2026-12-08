from fastapi import APIRouter, Response, status

from app.modules.identity.dependencies import SESSION_COOKIE
from app.shared.config import SettingsDep

router = APIRouter(tags=["identity"])


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response, settings: SettingsDep) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path="/api",
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
    )
