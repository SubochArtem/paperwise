from datetime import date
from typing import ClassVar, Literal
from uuid import UUID

from app.shared.events import Event


class ContractAnalyzed(Event):
    event_type: ClassVar[str] = "contracts.ContractAnalyzed"

    document_id: UUID
    extraction_id: UUID
    analysis_id: UUID
    decision: Literal["auto", "review"]


class ContractExpiring(Event):
    """A reminder that an organization's contract ends soon (published by a daily job)."""

    event_type: ClassVar[str] = "contracts.ContractExpiring"

    document_id: UUID
    number: str | None
    supplier_name: str | None
    end_date: date
    days_left: int
