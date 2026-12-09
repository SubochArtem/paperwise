from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentSource, DocumentStatus
from app.modules.documents.features.change_status import change_status
from app.modules.documents.features.upload_document import (
    EmptyFileError,
    IntakeResult,
    UnsupportedFileTypeError,
    receive_document,
)
from app.modules.documents.models import Document
from app.modules.documents.ports import FileStorage

__all__ = [
    "DocumentInfo",
    "DocumentSource",
    "DocumentStatus",
    "EmptyFileError",
    "FileStorage",
    "IntakeResult",
    "UnsupportedFileTypeError",
    "get_document",
    "get_documents",
    "receive_document",
    "start_rerun",
]


@dataclass(frozen=True)
class DocumentInfo:
    id: UUID
    filename: str
    file_key: str
    mime_type: str
    source: DocumentSource
    status: DocumentStatus
    source_ref: str | None
    created_at: datetime


async def get_document(session: AsyncSession, document_id: UUID) -> DocumentInfo | None:
    document = await session.get(Document, document_id)
    return _info(document) if document is not None else None


async def get_documents(session: AsyncSession, ids: Collection[UUID]) -> dict[UUID, DocumentInfo]:
    if not ids:
        return {}
    documents = await session.scalars(select(Document).where(Document.id.in_(ids)))
    return {document.id: _info(document) for document in documents}


def _info(document: Document) -> DocumentInfo:
    return DocumentInfo(
        id=document.id,
        filename=document.filename,
        file_key=document.file_key,
        mime_type=document.mime_type,
        source=DocumentSource(document.source),
        status=DocumentStatus(document.status),
        source_ref=document.source_ref,
        created_at=document.created_at,
    )


async def start_rerun(session: AsyncSession, document_id: UUID) -> bool:
    """Moves a failed document back to EXTRACTING; returns False if it is not failed.

    Does not commit: the caller publishes the rerun event in the same transaction, and the row
    lock makes a concurrent rerun of the same document wait and then see EXTRACTING.
    """
    status = await session.scalar(
        select(Document.status).where(Document.id == document_id).with_for_update()
    )
    if status != DocumentStatus.FAILED:
        return False
    return await change_status(session, document_id, DocumentStatus.EXTRACTING, reason="Rerun")
