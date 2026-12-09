from fastapi import APIRouter, Depends

from app.modules.identity.public import STAFF_ONLY, require_staff
from app.modules.notifications.features import (
    create_link_code,
    get_telegram_status,
    unlink_telegram,
)

router = APIRouter(dependencies=[Depends(require_staff)], responses=STAFF_ONLY)
router.include_router(get_telegram_status.router)
router.include_router(create_link_code.router)
router.include_router(unlink_telegram.router)
