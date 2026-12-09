from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import domain
from app.modules.documents.domain import DocumentSource
from app.modules.documents.features.upload_document import (
    EmptyFileError,
    UnsupportedFileTypeError,
    receive_document,
)
from app.modules.documents.models import Mailbox
from app.modules.documents.ports import FileStorage, MailboxClient
from app.shared.mail import MailboxError, MailboxLocation

logger = structlog.get_logger(__name__)

MESSAGES_PER_POLL = 20


class PollMailboxes:
    def __init__(
        self,
        session_factory: Callable[[], AbstractAsyncContextManager[AsyncSession]],
        client: MailboxClient,
        storage: FileStorage,
        max_attachment_bytes: int,
    ) -> None:
        self._session_factory = session_factory
        self._client = client
        self._storage = storage
        self._max_attachment_bytes = max_attachment_bytes

    async def __call__(self) -> int:
        """Polls every enabled mailbox once; returns the number of new documents."""
        async with self._session_factory() as session:
            ids = list(await session.scalars(select(Mailbox.id).where(Mailbox.enabled)))
        received = 0
        for mailbox_id in ids:
            async with self._session_factory() as session:
                mailbox = await session.get(Mailbox, mailbox_id)
                if mailbox is not None and mailbox.enabled:
                    received += await self._poll(session, mailbox)
        return received

    async def _poll(self, session: AsyncSession, mailbox: Mailbox) -> int:
        log = logger.bind(mailbox_id=str(mailbox.id))
        received = 0
        try:
            received = await self._fetch_and_store(session, mailbox)
        except MailboxError as error:
            mailbox.last_error = str(error)
            log.warning("mailbox_poll_failed", error=str(error))
        except Exception as error:
            # Storage or database trouble: keep the position, the messages are read again.
            await session.rollback()
            mailbox.last_error = f"{type(error).__name__}: {error}"[:1000]
            log.exception("mailbox_poll_crashed")
        else:
            mailbox.last_error = None
        mailbox.last_polled_at = datetime.now(UTC)
        await session.commit()
        return received

    async def _fetch_and_store(self, session: AsyncSession, mailbox: Mailbox) -> int:
        location = MailboxLocation(
            host=mailbox.host,
            port=mailbox.port,
            use_ssl=mailbox.use_ssl,
            username=mailbox.username,
            password=mailbox.password,
            folder=mailbox.folder,
        )
        batch = await self._client.fetch_new(
            location,
            after_uid=mailbox.last_uid,
            uid_validity=mailbox.uid_validity,
            limit=MESSAGES_PER_POLL,
        )
        if batch.reset_to_uid is not None:
            mailbox.uid_validity = batch.uid_validity
            mailbox.last_uid = batch.reset_to_uid
            logger.info("mailbox_baseline_set", mailbox_id=str(mailbox.id), uid=batch.reset_to_uid)
            return 0

        received = 0
        for message in batch.messages:
            for attachment in message.attachments:
                if len(attachment.data) > self._max_attachment_bytes:
                    continue
                try:
                    result = await receive_document(
                        session,
                        self._storage,
                        attachment.data,
                        filename=attachment.filename,
                        source=DocumentSource.EMAIL,
                        source_ref=domain.email_source_ref(message.sender, message.subject),
                    )
                except EmptyFileError, UnsupportedFileTypeError:
                    continue
                received += not result.duplicate
            # receive_document commits, so the position moves together with the documents.
            mailbox.last_uid = message.uid
            await session.commit()
        return received
