from fastapi import APIRouter

from app.modules.review.features import (
    approve_review,
    get_document_review,
    get_review,
    list_reviews,
    reject_review,
)

router = APIRouter()
router.include_router(list_reviews.router)
router.include_router(get_review.router)
router.include_router(get_document_review.router)
router.include_router(approve_review.router)
router.include_router(reject_review.router)
