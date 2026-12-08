from typing import ClassVar
from uuid import UUID

from app.shared.events import Event


class ExportRequested(Event):
    """Internal to export: one delivery of a document to one target."""

    event_type: ClassVar[str] = "export.ExportRequested"

    job_id: UUID
    document_id: UUID


class ExportCompleted(Event):
    """All export jobs of the document have succeeded."""

    event_type: ClassVar[str] = "export.ExportCompleted"

    document_id: UUID
    target_count: int


class ExportFailed(Event):
    event_type: ClassVar[str] = "export.ExportFailed"

    document_id: UUID
    job_id: UUID
    target_id: UUID
    error: str
