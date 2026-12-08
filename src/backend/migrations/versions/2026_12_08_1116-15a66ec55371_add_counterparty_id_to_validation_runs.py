"""add counterparty id to validation runs

Revision ID: 15a66ec55371
Revises: 814323c70b7e
Create Date: 2026-12-08 11:16:59.695698
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "15a66ec55371"
down_revision: str | Sequence[str] | None = "814323c70b7e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "validation_runs",
        sa.Column("counterparty_id", sa.Uuid(), nullable=True),
        schema="validation",
    )


def downgrade() -> None:
    op.drop_column("validation_runs", "counterparty_id", schema="validation")
