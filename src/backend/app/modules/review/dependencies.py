from typing import Annotated

from fastapi import Depends

from app.modules.identity.public import CurrentUserDep


async def current_reviewer(user: CurrentUserDep) -> str:
    return str(user.id)


ReviewerDep = Annotated[str, Depends(current_reviewer)]
