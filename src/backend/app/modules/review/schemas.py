from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.modules.documents.public import DocumentStatus
from app.modules.extraction.public import Contract, DocType, Invoice
from app.modules.review.domain import ReviewStatus


class ReviewSummary(BaseModel):
    id: UUID
    document_id: UUID
    status: ReviewStatus
    created_at: datetime
    completed_at: datetime | None
    completed_by: str | None
    filename: str | None
    supplier_name: str | None
    invoice_number: str | None
    currency: str | None
    gross_total: Decimal | None


class CorrectionOut(BaseModel):
    field_path: str
    old_value: str | None
    new_value: str | None


class ReviewDetail(ReviewSummary):
    extraction_id: UUID
    validation_run_id: UUID | None
    contract_analysis_id: UUID | None
    counterparty_id: UUID | None
    mime_type: str | None
    document_status: DocumentStatus | None
    doc_type: DocType | None
    extracted: Invoice | None
    approved: Invoice | None
    extracted_contract: Contract | None
    approved_contract: Contract | None
    corrections: list[CorrectionOut]
    rejection_reason: str | None
