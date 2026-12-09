from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.modules.documents.access import visible_to
from app.modules.documents.domain import DocumentStatus
from app.modules.documents.models import Document
from app.modules.documents.schemas import DocumentSummary
from app.modules.identity.public import CurrentUserDep
from app.shared.db import SessionDep

router = APIRouter(tags=["documents"])

MAX_LIMIT = 200


class DocumentList(BaseModel):
    items: list[DocumentSummary]
    total: int


@router.get("/documents")
async def list_documents(
    session: SessionDep,
    user: CurrentUserDep,
    status: Annotated[list[DocumentStatus] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentList:
    query = select(Document).where(visible_to(user))
    if status:
        query = query.where(Document.status.in_(status))
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    documents = await session.scalars(
        query.order_by(Document.created_at.desc(), Document.id.desc()).limit(limit).offset(offset)
    )
    return DocumentList(items=[DocumentSummary.from_model(d) for d in documents], total=total or 0)
