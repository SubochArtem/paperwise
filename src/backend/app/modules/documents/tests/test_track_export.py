from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentStatus
from app.modules.documents.features.track_export import on_export_completed
from app.modules.documents.models import StatusHistory
from app.modules.documents.tests.factories import add_document
from app.modules.export.events import ExportCompleted


async def test_export_completed_moves_document_to_exported(session: AsyncSession) -> None:
    document = await add_document(session, status=DocumentStatus.APPROVED)

    await on_export_completed(session, ExportCompleted(document_id=document.id, target_count=2))

    await session.refresh(document)
    assert document.status == DocumentStatus.EXPORTED
    reason = await session.scalar(
        select(StatusHistory.reason).where(StatusHistory.document_id == document.id)
    )
    assert reason == "Exported to 2 target(s)"
