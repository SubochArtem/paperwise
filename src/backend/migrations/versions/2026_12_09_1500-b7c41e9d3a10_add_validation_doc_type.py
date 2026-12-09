"""add validation run doc type

Revision ID: b7c41e9d3a10
Revises: a2d10725286d
Create Date: 2026-12-09 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7c41e9d3a10"
down_revision: str | Sequence[str] | None = "a2d10725286d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "validation_runs",
        sa.Column("doc_type", sa.String(length=50), nullable=True),
        schema="validation",
    )


def downgrade() -> None:
    op.drop_column("validation_runs", "doc_type", schema="validation")
