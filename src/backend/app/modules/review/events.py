from typing import ClassVar
from uuid import UUID

from app.shared.events import Event


class ReviewRequired(Event):
    event_type: ClassVar[str] = "review.ReviewRequired"

    document_id: UUID
    review_task_id: UUID


class DocumentApproved(Event):
    event_type: ClassVar[str] = "review.DocumentApproved"

    document_id: UUID
    extraction_id: UUID
    approved_by: str


class DocumentRejected(Event):
    event_type: ClassVar[str] = "review.DocumentRejected"

    document_id: UUID
    review_task_id: UUID
    rejected_by: str
    reason: str
