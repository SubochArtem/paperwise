from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentStatus
from app.modules.documents.features.change_status import change_status
from app.modules.export.events import ExportCompleted


async def on_export_completed(session: AsyncSession, event: ExportCompleted) -> None:
    await change_status(
        session,
        event.document_id,
        DocumentStatus.EXPORTED,
        reason=f"Exported to {event.target_count} target(s)",
    )
