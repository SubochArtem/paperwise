from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import public as documents
from app.modules.extraction import public as extraction
from app.modules.extraction.public import Contract, DocType, Invoice
from app.modules.identity.public import CurrentUser
from app.modules.review.domain import ReviewStatus
from app.modules.review.models import ApprovedDocument, FieldCorrection, ReviewTask
from app.modules.review.schemas import CorrectionOut, ReviewDetail, ReviewSummary


async def review_summaries(
    session: AsyncSession, tasks: Sequence[ReviewTask]
) -> list[ReviewSummary]:
    return [
        ReviewSummary.model_validate(detail.model_dump())
        for detail in await _details(session, tasks, with_corrections=False)
    ]


async def review_detail(session: AsyncSession, task: ReviewTask) -> ReviewDetail:
    [detail] = await _details(session, [task], with_corrections=True)
    return detail


async def _details(
    session: AsyncSession, tasks: Sequence[ReviewTask], *, with_corrections: bool
) -> list[ReviewDetail]:
    docs = await documents.get_documents(session, {t.document_id for t in tasks})
    extractions = await extraction.get_extractions(session, {t.extraction_id for t in tasks})
    approved_ids = {t.document_id for t in tasks if t.status == ReviewStatus.APPROVED}
    approved_rows = (
        {
            a.document_id: a
            for a in await session.scalars(
                select(ApprovedDocument).where(ApprovedDocument.document_id.in_(approved_ids))
            )
        }
        if approved_ids
        else {}
    )
    corrections: dict[UUID, list[CorrectionOut]] = {}
    if with_corrections:
        rows = await session.scalars(
            select(FieldCorrection)
            .where(FieldCorrection.task_id.in_([t.id for t in tasks]))
            .order_by(FieldCorrection.id)
        )
        for row in rows:
            corrections.setdefault(row.task_id, []).append(
                CorrectionOut(
                    field_path=row.field_path, old_value=row.old_value, new_value=row.new_value
                )
            )

    details = []
    for task in tasks:
        document = docs.get(task.document_id)
        result = extractions.get(task.extraction_id)
        extracted = result.invoice if result else None
        extracted_contract = result.contract if result else None
        approved = approved_rows.get(task.document_id)
        is_contract = approved is not None and approved.doc_type == DocType.CONTRACT
        final = (
            Invoice.model_validate(approved.data)
            if approved is not None and not is_contract
            else None
        )
        final_contract = (
            Contract.model_validate(approved.data) if approved is not None and is_contract else None
        )
        shown = final or extracted
        contract = final_contract or extracted_contract
        header: Invoice | Contract | None = shown or contract
        details.append(
            ReviewDetail(
                id=task.id,
                document_id=task.document_id,
                status=ReviewStatus(task.status),
                created_at=task.created_at,
                completed_at=task.completed_at,
                completed_by=task.completed_by,
                filename=document.filename if document else None,
                supplier_name=header.supplier.name if header else None,
                invoice_number=header.number if header else None,
                currency=header.currency if header else None,
                gross_total=(
                    shown.gross_total if shown else contract.total_amount if contract else None
                ),
                extraction_id=task.extraction_id,
                validation_run_id=task.validation_run_id,
                contract_analysis_id=task.contract_analysis_id,
                counterparty_id=task.counterparty_id,
                mime_type=document.mime_type if document else None,
                document_status=document.status if document else None,
                doc_type=result.doc_type if result else None,
                extracted=extracted,
                approved=final,
                extracted_contract=extracted_contract,
                approved_contract=final_contract,
                corrections=corrections.get(task.id, []),
                rejection_reason=task.rejection_reason,
            )
        )
    return details


async def get_visible_task(
    session: AsyncSession, user: CurrentUser, task_id: UUID, *, lock: bool = False
) -> ReviewTask | None:
    """None if the task does not exist or its document is not visible to the user."""
    query = select(ReviewTask).where(ReviewTask.id == task_id)
    task: ReviewTask | None = await session.scalar(query.with_for_update() if lock else query)
    if (
        task is None
        or await documents.get_visible_document(session, user, task.document_id) is None
    ):
        return None
    return task
