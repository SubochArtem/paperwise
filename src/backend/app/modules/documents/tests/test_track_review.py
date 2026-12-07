from uuid import uuid7

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentStatus
from app.modules.documents.features.track_review import on_document_approved, on_review_required
from app.modules.documents.models import StatusHistory
from app.modules.documents.tests.factories import add_document
from app.modules.review.events import DocumentApproved, ReviewRequired


async def test_review_required_moves_document_to_needs_review(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.VALIDATING)

    await on_review_required(
        session, ReviewRequired(document_id=document.id, review_task_id=uuid7())
    )

    await session.refresh(document)
    assert document.status == DocumentStatus.NEEDS_REVIEW


async def test_approval_moves_document_to_approved(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.VALIDATING)

    await on_document_approved(
        session,
        DocumentApproved(document_id=document.id, extraction_id=uuid7(), approved_by="system"),
    )

    await session.refresh(document)
    assert document.status == DocumentStatus.APPROVED
    reason = await session.scalar(
        select(StatusHistory.reason).where(StatusHistory.document_id == document.id)
    )
    assert reason == "Approved by system"


async def test_stale_review_required_after_approval_is_ignored(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.APPROVED)

    await on_review_required(
        session, ReviewRequired(document_id=document.id, review_task_id=uuid7())
    )

    await session.refresh(document)
    assert document.status == DocumentStatus.APPROVED
