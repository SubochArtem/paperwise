"""add counterparties

Revision ID: 814323c70b7e
Revises: 350e7c533443
Create Date: 2026-12-08 11:15:17.010332
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "814323c70b7e"
down_revision: str | Sequence[str] | None = "350e7c533443"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "counterparties",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("tax_id", sa.String(length=50), nullable=True),
        sa.Column("tax_id_key", sa.String(length=50), nullable=True),
        sa.Column("aliases", postgresql.ARRAY(sa.String(length=300)), nullable=False),
        sa.Column("name_keys", postgresql.ARRAY(sa.String(length=300)), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_counterparties")),
        schema="counterparties",
    )
    op.create_index(
        "uq_counterparties_tax_id_key",
        "counterparties",
        ["tax_id_key"],
        unique=True,
        schema="counterparties",
        postgresql_where=sa.text("tax_id_key IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_counterparties_tax_id_key",
        table_name="counterparties",
        schema="counterparties",
        postgresql_where=sa.text("tax_id_key IS NOT NULL"),
    )
    op.drop_table("counterparties", schema="counterparties")
