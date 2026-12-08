from typing import Annotated

from fastapi import Depends

# Placeholder until identity adds login; then this becomes the current user's id.
ANONYMOUS_REVIEWER = "anonymous"


async def current_reviewer() -> str:
    return ANONYMOUS_REVIEWER


ReviewerDep = Annotated[str, Depends(current_reviewer)]
