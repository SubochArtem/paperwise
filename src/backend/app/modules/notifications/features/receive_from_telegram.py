import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import public as documents
from app.modules.notifications import domain
from app.modules.notifications.messages import render, texts
from app.modules.notifications.models import TelegramLink

logger = structlog.get_logger(__name__)


async def receive_from_telegram(
    session: AsyncSession,
    storage: documents.FileStorage,
    link: TelegramLink,
    data: bytes,
    *,
    filename: str | None,
    message_id: int,
) -> str:
    """Takes in a file sent to the bot and returns the reply for the chat."""
    t = texts(link.language)
    origin = domain.TelegramOrigin(chat_id=link.chat_id, message_id=message_id)
    try:
        result = await documents.receive_document(
            session,
            storage,
            data,
            filename=filename,
            source=documents.DocumentSource.TELEGRAM,
            source_ref=domain.source_ref(origin),
        )
    except documents.EmptyFileError:
        return t.empty
    except documents.UnsupportedFileTypeError:
        return t.unsupported

    document = result.document
    logger.info(
        "telegram_document_received",
        document_id=str(document.id),
        user_id=str(link.user_id),
        duplicate=result.duplicate,
    )
    if result.duplicate:
        status = documents.DocumentStatus(document.status)
        return render(t.duplicate, filename=document.filename, status=t.statuses[status])
    return render(t.received, filename=document.filename)
