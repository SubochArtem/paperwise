from fastapi import APIRouter, status

from app.modules.identity.dependencies import UserModelDep
from app.modules.identity.schemas import Me
from app.shared.config import SettingsDep

router = APIRouter(tags=["identity"])


@router.get(
    "/auth/me",
    responses={status.HTTP_401_UNAUTHORIZED: {"description": "Not authenticated"}},
)
async def get_me(user: UserModelDep, settings: SettingsDep) -> Me:
    return Me.build(user, settings.demo_document_quota)
