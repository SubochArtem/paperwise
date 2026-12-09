from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select

from app.modules.documents.models import Mailbox
from app.shared.db import SessionDep

router = APIRouter(tags=["mailboxes"])

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Host = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Folder = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Password = Annotated[str, StringConstraints(max_length=500)]


class MailboxIn(BaseModel):
    name: Name
    host: Host
    port: Annotated[int, Field(ge=1, le=65535)] = 993
    use_ssl: bool = True
    username: Username
    # Write-only. Required on create; omitted on update: keep the stored password.
    password: Password | None = None
    folder: Folder = "INBOX"
    enabled: bool = True


class MailboxOut(BaseModel):
    id: UUID
    name: str
    host: str
    port: int
    use_ssl: bool
    username: str
    folder: str
    enabled: bool
    last_polled_at: datetime | None
    last_error: str | None
    created_at: datetime

    @classmethod
    def from_model(cls, mailbox: Mailbox) -> Self:
        return cls(
            id=mailbox.id,
            name=mailbox.name,
            host=mailbox.host,
            port=mailbox.port,
            use_ssl=mailbox.use_ssl,
            username=mailbox.username,
            folder=mailbox.folder,
            enabled=mailbox.enabled,
            last_polled_at=mailbox.last_polled_at,
            last_error=mailbox.last_error,
            created_at=mailbox.created_at,
        )


async def _get_or_404(session: SessionDep, mailbox_id: UUID) -> Mailbox:
    mailbox = await session.get(Mailbox, mailbox_id)
    if mailbox is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mailbox not found")
    return mailbox


@router.get("/mailboxes")
async def list_mailboxes(session: SessionDep) -> list[MailboxOut]:
    mailboxes = await session.scalars(
        select(Mailbox).order_by(func.lower(Mailbox.name), Mailbox.id)
    )
    return [MailboxOut.from_model(mailbox) for mailbox in mailboxes]


@router.post(
    "/mailboxes",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": "Password is required"}},
)
async def create_mailbox(body: MailboxIn, session: SessionDep) -> MailboxOut:
    if not body.password:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Password is required")
    mailbox = Mailbox(**body.model_dump(exclude={"password"}), password=body.password)
    session.add(mailbox)
    await session.commit()
    await session.refresh(mailbox)
    return MailboxOut.from_model(mailbox)


@router.put(
    "/mailboxes/{mailbox_id:uuid}",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Mailbox not found"}},
)
async def update_mailbox(mailbox_id: UUID, body: MailboxIn, session: SessionDep) -> MailboxOut:
    mailbox = await _get_or_404(session, mailbox_id)
    position_changed = (mailbox.host, mailbox.username, mailbox.folder) != (
        body.host,
        body.username,
        body.folder,
    )
    for field, value in body.model_dump(exclude={"password"}).items():
        setattr(mailbox, field, value)
    if body.password:
        mailbox.password = body.password
    if position_changed:
        mailbox.last_uid = None
        mailbox.uid_validity = None
    mailbox.last_error = None
    await session.commit()
    await session.refresh(mailbox)
    return MailboxOut.from_model(mailbox)


@router.delete(
    "/mailboxes/{mailbox_id:uuid}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Mailbox not found"}},
)
async def delete_mailbox(mailbox_id: UUID, session: SessionDep) -> Response:
    mailbox = await _get_or_404(session, mailbox_id)
    await session.delete(mailbox)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
