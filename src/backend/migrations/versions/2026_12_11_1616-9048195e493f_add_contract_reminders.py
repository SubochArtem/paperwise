"""add contract reminders

Revision ID: 9048195e493f
Revises: eac4fce6ee80
Create Date: 2026-12-11 16:16:56.674655
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9048195e493f"
down_revision: str | Sequence[str] | None = "eac4fce6ee80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reminders",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("days_before", sa.Integer(), nullable=False),
        sa.Column(
            "sent_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("document_id", "days_before", name=op.f("pk_reminders")),
        schema="contracts",
    )


def downgrade() -> None:
    op.drop_table("reminders", schema="contracts")
