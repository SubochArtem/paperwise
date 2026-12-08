from fastapi import APIRouter, status

from app.modules.identity.dependencies import CurrentUserDep
from app.modules.identity.schemas import CurrentUser

router = APIRouter(tags=["identity"])


@router.get(
    "/auth/me",
    responses={status.HTTP_401_UNAUTHORIZED: {"description": "Not authenticated"}},
)
async def get_me(user: CurrentUserDep) -> CurrentUser:
    return user
