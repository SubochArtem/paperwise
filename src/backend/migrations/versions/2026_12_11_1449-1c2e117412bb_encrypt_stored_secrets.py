"""encrypt stored secrets

Revision ID: 1c2e117412bb
Revises: eab663536386
Create Date: 2026-12-11 14:49:03.755329
"""

from collections.abc import Callable, Sequence

import sqlalchemy as sa
from alembic import op
from cryptography.fernet import InvalidToken

from app.shared.crypto import get_cipher

revision: str = "1c2e117412bb"
down_revision: str | Sequence[str] | None = "eab663536386"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "mailboxes",
        "password",
        existing_type=sa.VARCHAR(length=500),
        type_=sa.Text(),
        existing_nullable=False,
        schema="documents",
    )
    _convert(_encrypt)


def downgrade() -> None:
    _convert(get_cipher().decrypt)
    op.alter_column(
        "mailboxes",
        "password",
        existing_type=sa.Text(),
        type_=sa.VARCHAR(length=500),
        existing_nullable=False,
        schema="documents",
    )


def _encrypt(value: str) -> str:
    cipher = get_cipher()
    try:
        cipher.decrypt(value)
    except InvalidToken:
        return cipher.encrypt(value)
    return value


def _convert(convert: Callable[[str], str]) -> None:
    bind = op.get_bind()
    mailboxes = bind.execute(sa.text("SELECT id, password FROM documents.mailboxes")).all()
    for mailbox_id, password in mailboxes:
        bind.execute(
            sa.text("UPDATE documents.mailboxes SET password = :password WHERE id = :id"),
            {"id": mailbox_id, "password": convert(password)},
        )
    targets = bind.execute(
        sa.text(
            "SELECT id, config->>'secret' FROM export.export_targets"
            " WHERE config->>'secret' IS NOT NULL"
        )
    ).all()
    for target_id, secret in targets:
        bind.execute(
            sa.text(
                "UPDATE export.export_targets"
                " SET config = jsonb_set(config, '{secret}', to_jsonb(CAST(:secret AS text)))"
                " WHERE id = :id"
            ),
            {"id": target_id, "secret": convert(secret)},
        )
