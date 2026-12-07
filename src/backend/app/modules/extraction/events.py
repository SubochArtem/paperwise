from typing import ClassVar
from uuid import UUID

from app.shared.events import Event


class ExtractionStarted(Event):
    event_type: ClassVar[str] = "extraction.ExtractionStarted"

    document_id: UUID
    file_key: str
    mime_type: str


class ExtractionCompleted(Event):
    event_type: ClassVar[str] = "extraction.ExtractionCompleted"

    document_id: UUID
    extraction_id: UUID
    doc_type: str
    page_count: int


class ExtractionFailed(Event):
    event_type: ClassVar[str] = "extraction.ExtractionFailed"

    document_id: UUID
    extraction_id: UUID
    reason: str
