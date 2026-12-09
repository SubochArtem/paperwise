from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, Select, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models import Document
from app.modules.identity.public import CurrentUser, sees_all_data


def visible_to(user: CurrentUser) -> ColumnElement[bool]:
    return true() if sees_all_data(user) else Document.owner_id == user.id


def can_see(user: CurrentUser, document: Document) -> bool:
    return sees_all_data(user) or document.owner_id == user.id


async def get_visible_or_404(
    session: AsyncSession, user: CurrentUser, document_id: UUID
) -> Document:
    document = await session.get(Document, document_id)
    # Someone else's document is reported as missing, not forbidden, so ids reveal nothing.
    if document is None or not can_see(user, document):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return document


def ids_owned_by(owner_id: UUID | None) -> Select[UUID]:
    return select(Document.id).where(Document.owner_id.is_not_distinct_from(owner_id))
