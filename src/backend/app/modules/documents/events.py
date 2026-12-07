from typing import ClassVar
from uuid import UUID

from app.shared.events import Event


class DocumentReceived(Event):
    event_type: ClassVar[str] = "documents.DocumentReceived"

    document_id: UUID
    file_key: str
    mime_type: str
    source: str
