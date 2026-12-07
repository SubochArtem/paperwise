"""add review tasks and approved documents

Revision ID: 350e7c533443
Revises: 77bf675323b3
Create Date: 2026-12-08 00:46:22.426921
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "350e7c533443"
down_revision: str | Sequence[str] | None = "77bf675323b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "approved_documents",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("extraction_id", sa.Uuid(), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("counterparty_id", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.String(length=100), nullable=False),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("document_id", name=op.f("pk_approved_documents")),
        schema="review",
    )
    op.create_table(
        "review_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("extraction_id", sa.Uuid(), nullable=False),
        sa.Column("validation_run_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_tasks")),
        schema="review",
    )
    op.create_index(
        op.f("ix_review_review_tasks_document_id"),
        "review_tasks",
        ["document_id"],
        unique=False,
        schema="review",
    )
    op.create_index(
        "uq_review_tasks_pending_document_id",
        "review_tasks",
        ["document_id"],
        unique=True,
        schema="review",
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_review_tasks_pending_document_id",
        table_name="review_tasks",
        schema="review",
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.drop_index(
        op.f("ix_review_review_tasks_document_id"), table_name="review_tasks", schema="review"
    )
    op.drop_table("review_tasks", schema="review")
    op.drop_table("approved_documents", schema="review")
