from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.public import Invoice
from app.modules.review.domain import ReviewStatus
from app.modules.review.models import ApprovedDocument, ReviewTask

__all__ = ["ApprovedInvoice", "get_approved_document", "rejected_documents"]


@dataclass(frozen=True)
class ApprovedInvoice:
    document_id: UUID
    invoice: Invoice
    counterparty_id: UUID | None
    approved_by: str
    approved_at: datetime


async def get_approved_document(session: AsyncSession, document_id: UUID) -> ApprovedInvoice | None:
    approved = await session.get(ApprovedDocument, document_id)
    if approved is None:
        return None
    return ApprovedInvoice(
        document_id=approved.document_id,
        invoice=Invoice.model_validate(approved.data),
        counterparty_id=approved.counterparty_id,
        approved_by=approved.approved_by,
        approved_at=approved.approved_at,
    )


async def rejected_documents(session: AsyncSession, document_ids: Collection[UUID]) -> set[UUID]:
    if not document_ids:
        return set()
    rejected = await session.scalars(
        select(ReviewTask.document_id).where(
            ReviewTask.document_id.in_(document_ids), ReviewTask.status == ReviewStatus.REJECTED
        )
    )
    return set(rejected)
