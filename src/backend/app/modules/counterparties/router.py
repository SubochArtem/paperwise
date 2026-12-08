from fastapi import APIRouter

from app.modules.counterparties.features import (
    create_counterparty,
    delete_counterparty,
    get_counterparty,
    list_counterparties,
    list_counterparty_documents,
    update_counterparty,
)

router = APIRouter()
router.include_router(list_counterparties.router)
router.include_router(create_counterparty.router)
router.include_router(get_counterparty.router)
router.include_router(update_counterparty.router)
router.include_router(delete_counterparty.router)
router.include_router(list_counterparty_documents.router)
