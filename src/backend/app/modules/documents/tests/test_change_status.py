from uuid import uuid7

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import domain
from app.modules.documents.domain import DocumentStatus
from app.modules.documents.features.change_status import change_status
from app.modules.documents.models import Document, StatusHistory
from app.modules.documents.tests.factories import add_document


async def history(
    session: AsyncSession, document: Document
) -> list[tuple[str | None, str, str | None]]:
    rows = await session.scalars(
        select(StatusHistory)
        .where(StatusHistory.document_id == document.id)
        .order_by(StatusHistory.id)
    )
    return [(row.from_status, row.to_status, row.reason) for row in rows]


async def test_changes_status_and_records_history(session: AsyncSession) -> None:
    document = await add_document(session)

    assert await change_status(session, document.id, DocumentStatus.EXTRACTING)
    assert await change_status(session, document.id, DocumentStatus.FAILED, reason="LLM timeout")

    await session.refresh(document)
    assert document.status == DocumentStatus.FAILED
    assert await history(session, document) == [
        ("received", "extracting", None),
        ("extracting", "failed", "LLM timeout"),
    ]


async def test_ignores_stale_event(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.NEEDS_REVIEW)

    assert not await change_status(session, document.id, DocumentStatus.VALIDATING)

    await session.refresh(document)
    assert document.status == DocumentStatus.NEEDS_REVIEW
    assert await history(session, document) == []


async def test_ignores_repeated_status(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.APPROVED)

    assert not await change_status(session, document.id, DocumentStatus.APPROVED)
    assert await history(session, document) == []


async def test_truncates_long_reason(session: AsyncSession) -> None:
    document = await add_document(session)

    await change_status(session, document.id, DocumentStatus.FAILED, reason="x" * 5000)

    [(_, _, reason)] = await history(session, document)
    assert reason is not None
    assert len(reason) == domain.MAX_STATUS_REASON_LENGTH


async def test_unknown_document_raises(session: AsyncSession) -> None:
    with pytest.raises(LookupError):
        await change_status(session, uuid7(), DocumentStatus.EXTRACTING)
