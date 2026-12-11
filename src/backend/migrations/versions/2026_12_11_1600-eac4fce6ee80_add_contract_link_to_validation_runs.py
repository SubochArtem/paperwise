"""add contract link to validation runs

Revision ID: eac4fce6ee80
Revises: a9fa0a097005
Create Date: 2026-12-11 16:00:21.766667
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "eac4fce6ee80"
down_revision: str | Sequence[str] | None = "a9fa0a097005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "validation_runs", sa.Column("net_total", sa.Numeric(), nullable=True), schema="validation"
    )
    op.add_column(
        "validation_runs",
        sa.Column("contract_document_id", sa.Uuid(), nullable=True),
        schema="validation",
    )
    op.create_index(
        op.f("ix_validation_validation_runs_contract_document_id"),
        "validation_runs",
        ["contract_document_id"],
        unique=False,
        schema="validation",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_validation_validation_runs_contract_document_id"),
        table_name="validation_runs",
        schema="validation",
    )
    op.drop_column("validation_runs", "contract_document_id", schema="validation")
    op.drop_column("validation_runs", "net_total", schema="validation")
