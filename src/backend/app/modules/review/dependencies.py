from typing import Annotated

from fastapi import Depends

from app.modules.identity.public import CurrentUser, CurrentUserDep


async def current_reviewer(user: CurrentUserDep) -> CurrentUser:
    return user


ReviewerDep = Annotated[CurrentUser, Depends(current_reviewer)]
