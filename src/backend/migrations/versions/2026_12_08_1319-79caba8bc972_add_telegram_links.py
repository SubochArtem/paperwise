"""add telegram links

Revision ID: 79caba8bc972
Revises: 885266d607e2
Create Date: 2026-12-08 13:19:34.553288
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "79caba8bc972"
down_revision: str | Sequence[str] | None = "885266d607e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "telegram_link_codes",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_telegram_link_codes")),
        schema="notifications",
    )
    op.create_index(
        op.f("ix_notifications_telegram_link_codes_user_id"),
        "telegram_link_codes",
        ["user_id"],
        unique=False,
        schema="notifications",
    )
    op.create_table(
        "telegram_links",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("language", sa.String(length=5), nullable=False),
        sa.Column(
            "linked_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_telegram_links")),
        sa.UniqueConstraint("chat_id", name=op.f("uq_telegram_links_chat_id")),
        schema="notifications",
    )


def downgrade() -> None:
    op.drop_table("telegram_links", schema="notifications")
    op.drop_index(
        op.f("ix_notifications_telegram_link_codes_user_id"),
        table_name="telegram_link_codes",
        schema="notifications",
    )
    op.drop_table("telegram_link_codes", schema="notifications")
