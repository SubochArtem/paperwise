from typing import ClassVar, Literal
from uuid import UUID

from app.shared.events import Event


class ValidationCompleted(Event):
    event_type: ClassVar[str] = "validation.ValidationCompleted"

    document_id: UUID
    extraction_id: UUID
    validation_run_id: UUID
    decision: Literal["auto", "review"]
