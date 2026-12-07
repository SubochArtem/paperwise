"""add validation runs and issues

Revision ID: 77bf675323b3
Revises: f55a1f0690dd
Create Date: 2026-12-08 00:35:57.743074
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "77bf675323b3"
down_revision: str | Sequence[str] | None = "f55a1f0690dd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "validation_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("extraction_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("supplier_key", sa.String(length=300), nullable=True),
        sa.Column("number_key", sa.String(length=100), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("gross_total", sa.Numeric(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_validation_runs")),
        sa.UniqueConstraint("extraction_id", name=op.f("uq_validation_runs_extraction_id")),
        schema="validation",
    )
    op.create_index(
        op.f("ix_validation_validation_runs_document_id"),
        "validation_runs",
        ["document_id"],
        unique=False,
        schema="validation",
    )
    op.create_index(
        op.f("ix_validation_validation_runs_number_key"),
        "validation_runs",
        ["number_key"],
        unique=False,
        schema="validation",
    )
    op.create_index(
        op.f("ix_validation_validation_runs_supplier_key"),
        "validation_runs",
        ["supplier_key"],
        unique=False,
        schema="validation",
    )
    op.create_table(
        "validation_issues",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("rule_code", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("field_path", sa.String(length=200), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["validation.validation_runs.id"],
            name=op.f("fk_validation_issues_run_id_validation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_validation_issues")),
        schema="validation",
    )
    op.create_index(
        op.f("ix_validation_validation_issues_run_id"),
        "validation_issues",
        ["run_id"],
        unique=False,
        schema="validation",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_validation_validation_issues_run_id"),
        table_name="validation_issues",
        schema="validation",
    )
    op.drop_table("validation_issues", schema="validation")
    op.drop_index(
        op.f("ix_validation_validation_runs_supplier_key"),
        table_name="validation_runs",
        schema="validation",
    )
    op.drop_index(
        op.f("ix_validation_validation_runs_number_key"),
        table_name="validation_runs",
        schema="validation",
    )
    op.drop_index(
        op.f("ix_validation_validation_runs_document_id"),
        table_name="validation_runs",
        schema="validation",
    )
    op.drop_table("validation_runs", schema="validation")
