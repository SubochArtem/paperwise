import asyncio
import imaplib
import socket

from imap_tools import MailBox, MailBoxUnencrypted
from imap_tools.errors import ImapToolsError

from app.shared.mail import (
    MailAttachment,
    MailboxBatch,
    MailboxError,
    MailboxLocation,
    MailMessage,
)

TIMEOUT_SECONDS = 30.0
MAX_ERROR_LENGTH = 500
MAX_UID_WINDOW = 1000


class ImapMailboxClient:
    async def fetch_new(
        self,
        location: MailboxLocation,
        *,
        after_uid: int | None,
        uid_validity: int | None,
        limit: int,
    ) -> MailboxBatch:
        try:
            return await asyncio.to_thread(_fetch_new, location, after_uid, uid_validity, limit)
        except (ImapToolsError, imaplib.IMAP4.error, OSError) as error:
            raise MailboxError(f"{type(error).__name__}: {error}"[:MAX_ERROR_LENGTH]) from error


def _connect(location: MailboxLocation) -> MailBox | MailBoxUnencrypted:
    if location.use_ssl:
        return MailBox(location.host, location.port, timeout=TIMEOUT_SECONDS)
    return MailBoxUnencrypted(location.host, location.port, timeout=TIMEOUT_SECONDS)


def _fetch_new(
    location: MailboxLocation, after_uid: int | None, uid_validity: int | None, limit: int
) -> MailboxBatch:
    socket.setdefaulttimeout(TIMEOUT_SECONDS)
    with _connect(location).login(location.username, location.password) as mailbox:
        mailbox.folder.set(location.folder, readonly=True)
        status = mailbox.folder.status(location.folder, ["UIDNEXT", "UIDVALIDITY"])
        current_validity = status["UIDVALIDITY"]
        last_existing = status["UIDNEXT"] - 1
        if after_uid is None or uid_validity != current_validity:
            return MailboxBatch(current_validity, last_existing, [])
        if last_existing <= after_uid:
            return MailboxBatch(current_validity, None, [])

        # Explicit UIDs instead of SEARCH "n:*", which always returns the last message even when it
        # is older than n; UIDs of deleted messages simply return nothing.
        window_end = min(last_existing, after_uid + MAX_UID_WINDOW)
        uids = [str(uid) for uid in range(after_uid + 1, window_end + 1)]
        messages = [
            MailMessage(
                uid=int(message.uid),
                sender=message.from_,
                subject=message.subject,
                attachments=[
                    MailAttachment(attachment.filename or None, attachment.payload)
                    for attachment in message.attachments
                    if attachment.content_disposition != "inline"
                ],
            )
            for message in mailbox.fetch(uid_list=uids, mark_seen=False, bulk=False, limit=limit)
            if message.uid is not None
        ]
        if not messages:
            return MailboxBatch(current_validity, window_end, [])
        return MailboxBatch(current_validity, None, messages)
