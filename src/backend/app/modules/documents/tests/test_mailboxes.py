from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.domain import DocumentSource
from app.modules.documents.features.poll_mailboxes import PollMailboxes
from app.modules.documents.models import Document, Mailbox
from app.modules.documents.tests.fakes import FakeMailboxClient, InMemoryFileStorage
from app.shared.mail import (
    MailAttachment,
    MailboxBatch,
    MailboxError,
    MailMessage,
)

PDF = b"%PDF-1.7\n%%EOF\n"
MAX_BYTES = 1024

BODY = {
    "name": "Invoices",
    "host": "imap.example.com",
    "username": "ap@example.com",
    "password": "secret",
}


@pytest.fixture
def mail() -> FakeMailboxClient:
    return FakeMailboxClient()


@pytest.fixture
def poll(
    session: AsyncSession, mail: FakeMailboxClient, storage: InMemoryFileStorage
) -> PollMailboxes:
    @asynccontextmanager
    async def same_session() -> AsyncIterator[AsyncSession]:
        yield session

    return PollMailboxes(same_session, mail, storage, MAX_BYTES)


async def add_mailbox(
    session: AsyncSession, *, last_uid: int | None = None, uid_validity: int | None = None
) -> Mailbox:
    mailbox = Mailbox(
        name="Invoices",
        host="imap.example.com",
        port=993,
        use_ssl=True,
        username="ap@example.com",
        password="secret",
        folder="INBOX",
        last_uid=last_uid,
        uid_validity=uid_validity,
    )
    session.add(mailbox)
    await session.commit()
    return mailbox


def message(uid: int, *attachments: MailAttachment) -> MailMessage:
    return MailMessage(
        uid=uid, sender="boss@example.com", subject=f"Mail {uid}", attachments=attachments
    )


async def test_first_poll_only_records_position(
    poll: PollMailboxes, mail: FakeMailboxClient, session: AsyncSession
) -> None:
    mailbox = await add_mailbox(session)
    mail.batch = MailboxBatch(uid_validity=7, reset_to_uid=120, messages=[])

    assert await poll() == 0

    assert (mailbox.last_uid, mailbox.uid_validity) == (120, 7)
    assert mailbox.last_polled_at is not None
    assert mailbox.last_error is None
    assert mail.calls == [(None, None)]
    assert (await session.scalars(select(Document))).all() == []


async def test_poll_imports_supported_attachments_and_moves_position(
    poll: PollMailboxes, mail: FakeMailboxClient, session: AsyncSession
) -> None:
    mailbox = await add_mailbox(session, last_uid=10, uid_validity=7)
    mail.batch = MailboxBatch(
        uid_validity=7,
        reset_to_uid=None,
        messages=[
            message(
                11,
                MailAttachment("invoice.pdf", PDF),
                MailAttachment("notes.txt", b"hello"),
                MailAttachment("huge.pdf", PDF + b"x" * MAX_BYTES),
            ),
            message(12),
        ],
    )

    assert await poll() == 1

    documents = (await session.scalars(select(Document))).all()
    assert [(d.filename, d.source, d.source_ref) for d in documents] == [
        ("invoice.pdf", DocumentSource.EMAIL, "boss@example.com: Mail 11")
    ]
    assert mailbox.last_uid == 12
    assert mail.calls == [(10, 7)]


async def test_same_attachment_twice_makes_one_document(
    poll: PollMailboxes, mail: FakeMailboxClient, session: AsyncSession
) -> None:
    await add_mailbox(session, last_uid=1, uid_validity=7)
    attachment = MailAttachment("a.pdf", PDF)
    mail.batch = MailboxBatch(7, None, [message(2, attachment), message(3, attachment)])

    assert await poll() == 1


async def test_server_error_is_recorded_and_position_kept(
    poll: PollMailboxes, mail: FakeMailboxClient, session: AsyncSession
) -> None:
    mailbox = await add_mailbox(session, last_uid=5, uid_validity=7)
    mail.error = MailboxError("AUTHENTICATIONFAILED")

    assert await poll() == 0

    assert mailbox.last_error == "AUTHENTICATIONFAILED"
    assert mailbox.last_uid == 5

    mail.error = None
    mail.batch = MailboxBatch(7, None, [])
    await poll()
    assert mailbox.last_error is None


async def test_disabled_mailbox_is_not_polled(
    poll: PollMailboxes, mail: FakeMailboxClient, session: AsyncSession
) -> None:
    mailbox = await add_mailbox(session)
    mailbox.enabled = False
    await session.commit()

    await poll()

    assert mail.calls == []


async def test_create_hides_password_and_requires_it(client: AsyncClient) -> None:
    created = await client.post("/api/mailboxes", json=BODY)

    assert created.status_code == 201
    assert "password" not in created.json()
    assert created.json()["port"] == 993
    assert created.json()["folder"] == "INBOX"

    missing = await client.post(
        "/api/mailboxes", json={k: v for k, v in BODY.items() if k != "password"}
    )
    assert missing.status_code == 422


async def test_update_keeps_password_and_resets_position_when_folder_changes(
    client: AsyncClient, session: AsyncSession
) -> None:
    mailbox_id = (await client.post("/api/mailboxes", json=BODY)).json()["id"]
    mailbox = await session.get(Mailbox, mailbox_id)
    assert mailbox is not None
    mailbox.last_uid, mailbox.uid_validity = 50, 7
    await session.commit()

    same = {k: v for k, v in BODY.items() if k != "password"}
    assert (
        await client.put(f"/api/mailboxes/{mailbox_id}", json={**same, "name": "AP"})
    ).status_code == 200
    assert mailbox.password == "secret"
    stored = await session.scalar(
        text("SELECT password FROM documents.mailboxes WHERE id = :id"), {"id": mailbox_id}
    )
    assert stored is not None
    assert stored != "secret"
    assert mailbox.last_uid == 50

    moved = await client.put(f"/api/mailboxes/{mailbox_id}", json={**same, "folder": "Invoices"})
    assert moved.status_code == 200
    assert mailbox.password == "secret"
    assert mailbox.last_uid is None
    assert mailbox.uid_validity is None


async def test_list_and_delete(client: AsyncClient) -> None:
    mailbox_id = (await client.post("/api/mailboxes", json=BODY)).json()["id"]

    assert [m["id"] for m in (await client.get("/api/mailboxes")).json()] == [mailbox_id]
    assert (await client.delete(f"/api/mailboxes/{mailbox_id}")).status_code == 204
    assert (await client.delete(f"/api/mailboxes/{mailbox_id}")).status_code == 404
    assert (await client.get("/api/mailboxes")).json() == []
