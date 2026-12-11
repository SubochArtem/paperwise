from fastapi import APIRouter

from app.modules.contracts.features import get_contract, list_contracts

router = APIRouter()
router.include_router(list_contracts.router)
router.include_router(get_contract.router)
