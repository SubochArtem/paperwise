from typing import ClassVar, Literal
from uuid import UUID

from app.shared.events import Event


class ContractAnalyzed(Event):
    event_type: ClassVar[str] = "contracts.ContractAnalyzed"

    document_id: UUID
    extraction_id: UUID
    analysis_id: UUID
    decision: Literal["auto", "review"]
