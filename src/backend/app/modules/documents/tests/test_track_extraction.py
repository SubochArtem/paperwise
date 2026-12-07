from uuid import uuid7

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentStatus
from app.modules.documents.features.track_extraction import (
    on_extraction_completed,
    on_extraction_failed,
    on_extraction_started,
)
from app.modules.documents.tests.factories import add_document
from app.modules.extraction.events import ExtractionCompleted, ExtractionFailed, ExtractionStarted


async def test_started_moves_document_to_extracting(session: AsyncSession) -> None:
    document = await add_document(session)

    await on_extraction_started(
        session,
        ExtractionStarted(document_id=document.id, file_key=document.file_key, mime_type="x"),
    )

    await session.refresh(document)
    assert document.status == DocumentStatus.EXTRACTING


async def test_completed_moves_document_to_validating(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.EXTRACTING)

    await on_extraction_completed(
        session,
        ExtractionCompleted(
            document_id=document.id, extraction_id=uuid7(), doc_type="invoice", page_count=2
        ),
    )

    await session.refresh(document)
    assert document.status == DocumentStatus.VALIDATING
    assert (document.doc_type, document.page_count) == ("invoice", 2)


async def test_late_completed_still_records_type_and_pages(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.NEEDS_REVIEW)

    await on_extraction_completed(
        session,
        ExtractionCompleted(
            document_id=document.id, extraction_id=uuid7(), doc_type="other", page_count=1
        ),
    )

    await session.refresh(document)
    assert document.status == DocumentStatus.NEEDS_REVIEW
    assert (document.doc_type, document.page_count) == ("other", 1)


async def test_failed_moves_document_to_failed(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.EXTRACTING)

    await on_extraction_failed(
        session,
        ExtractionFailed(document_id=document.id, extraction_id=uuid7(), reason="PDF is broken"),
    )

    await session.refresh(document)
    assert document.status == DocumentStatus.FAILED
