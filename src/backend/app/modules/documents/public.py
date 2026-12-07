from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentSource, DocumentStatus
from app.modules.documents.models import Document

__all__ = ["DocumentInfo", "DocumentSource", "DocumentStatus", "get_document"]


@dataclass(frozen=True)
class DocumentInfo:
    id: UUID
    filename: str
    file_key: str
    mime_type: str
    source: DocumentSource
    status: DocumentStatus


async def get_document(session: AsyncSession, document_id: UUID) -> DocumentInfo | None:
    document = await session.get(Document, document_id)
    if document is None:
        return None
    return DocumentInfo(
        id=document.id,
        filename=document.filename,
        file_key=document.file_key,
        mime_type=document.mime_type,
        source=DocumentSource(document.source),
        status=DocumentStatus(document.status),
    )
