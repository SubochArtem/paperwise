from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentStatus
from app.shared.pg_notify import notify

STATUS_CHANNEL = "documents_status"


class DocumentStatusChanged(BaseModel):
    document_id: UUID
    # Lets the stream skip other owners' documents for demo users.
    owner_id: UUID | None
    status: DocumentStatus
    previous_status: DocumentStatus | None


async def notify_status_changed(
    session: AsyncSession,
    document_id: UUID,
    status: DocumentStatus,
    previous_status: DocumentStatus | None,
    *,
    owner_id: UUID | None,
) -> None:
    message = DocumentStatusChanged(
        document_id=document_id,
        owner_id=owner_id,
        status=status,
        previous_status=previous_status,
    )
    await notify(session, STATUS_CHANNEL, message.model_dump_json())
