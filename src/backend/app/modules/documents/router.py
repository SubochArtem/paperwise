from fastapi import APIRouter

from app.modules.documents.features import upload_document

router = APIRouter()
router.include_router(upload_document.router)
