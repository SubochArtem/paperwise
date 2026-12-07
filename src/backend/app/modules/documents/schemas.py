from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.modules.documents.domain import DocumentSource, DocumentStatus
from app.modules.documents.models import Document


class DocumentSummary(BaseModel):
    id: UUID
    filename: str
    mime_type: str
    size_bytes: int
    page_count: int | None
    doc_type: str | None
    status: DocumentStatus
    source: DocumentSource
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, document: Document) -> DocumentSummary:
        return cls(
            id=document.id,
            filename=document.filename,
            mime_type=document.mime_type,
            size_bytes=document.size_bytes,
            page_count=document.page_count,
            doc_type=document.doc_type,
            status=DocumentStatus(document.status),
            source=DocumentSource(document.source),
            created_at=document.created_at,
            updated_at=document.updated_at,
        )
