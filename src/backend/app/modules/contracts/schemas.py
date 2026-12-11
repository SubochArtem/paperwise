from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.modules.contracts.domain import ContractRule, ContractState, Decision, Severity
from app.modules.extraction.public import Contract


class ContractIssueOut(BaseModel):
    rule: ContractRule
    severity: Severity
    field_path: str | None
    message: str
    params: dict[str, str]


class ContractAnalysisOut(BaseModel):
    analysis_id: UUID
    extraction_id: UUID
    decision: Decision
    created_at: datetime
    issues: list[ContractIssueOut]


class ContractSummary(BaseModel):
    document_id: UUID
    filename: str | None
    number: str | None
    signed_date: date | None
    subject: str | None
    supplier_name: str | None
    customer_name: str | None
    currency: str | None
    total_amount: Decimal | None
    start_date: date | None
    end_date: date | None
    auto_renewal: bool | None
    state: ContractState
    approved_at: datetime


class ContractDetail(BaseModel):
    document_id: UUID
    filename: str | None
    mime_type: str | None
    analysis: ContractAnalysisOut | None
    extracted: Contract | None
    # Values a reviewer (or auto-approval) confirmed; None until the contract is approved.
    approved: Contract | None
    state: ContractState | None
