from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel
from sqlalchemy import select

from app.modules.documents.access import get_visible_or_404
from app.modules.documents.domain import DocumentStatus
from app.modules.documents.models import StatusHistory
from app.modules.documents.schemas import DocumentSummary
from app.modules.identity.public import CurrentUserDep
from app.shared.db import SessionDep

router = APIRouter(tags=["documents"])


class StatusChange(BaseModel):
    from_status: DocumentStatus | None
    to_status: DocumentStatus
    reason: str | None
    at: datetime


class DocumentDetails(DocumentSummary):
    source_ref: str | None
    history: list[StatusChange]


@router.get(
    "/documents/{document_id:uuid}",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Document not found"}},
)
async def get_document(
    document_id: UUID, session: SessionDep, user: CurrentUserDep
) -> DocumentDetails:
    document = await get_visible_or_404(session, user, document_id)
    history = await session.scalars(
        select(StatusHistory)
        .where(StatusHistory.document_id == document_id)
        .order_by(StatusHistory.at, StatusHistory.id)
    )
    return DocumentDetails(
        **DocumentSummary.from_model(document).model_dump(),
        source_ref=document.source_ref,
        history=[
            StatusChange(
                from_status=DocumentStatus(h.from_status) if h.from_status else None,
                to_status=DocumentStatus(h.to_status),
                reason=h.reason,
                at=h.at,
            )
            for h in history
        ],
    )
