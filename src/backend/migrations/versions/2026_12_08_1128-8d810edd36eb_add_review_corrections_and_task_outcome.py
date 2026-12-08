"""add review corrections and task outcome

Revision ID: 8d810edd36eb
Revises: 15a66ec55371
Create Date: 2026-12-08 11:28:42.108947
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8d810edd36eb"
down_revision: str | Sequence[str] | None = "15a66ec55371"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "field_corrections",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("field_path", sa.String(length=200), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["review.review_tasks.id"],
            name=op.f("fk_field_corrections_task_id_review_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_field_corrections")),
        schema="review",
    )
    op.create_index(
        op.f("ix_review_field_corrections_task_id"),
        "field_corrections",
        ["task_id"],
        unique=False,
        schema="review",
    )
    op.add_column(
        "review_tasks", sa.Column("counterparty_id", sa.Uuid(), nullable=True), schema="review"
    )
    op.add_column(
        "review_tasks",
        sa.Column("completed_by", sa.String(length=100), nullable=True),
        schema="review",
    )
    op.add_column(
        "review_tasks", sa.Column("rejection_reason", sa.Text(), nullable=True), schema="review"
    )
    op.execute(
        "UPDATE review.review_tasks t SET counterparty_id = r.counterparty_id"
        " FROM validation.validation_runs r WHERE r.id = t.validation_run_id"
    )


def downgrade() -> None:
    op.drop_column("review_tasks", "rejection_reason", schema="review")
    op.drop_column("review_tasks", "completed_by", schema="review")
    op.drop_column("review_tasks", "counterparty_id", schema="review")
    op.drop_index(
        op.f("ix_review_field_corrections_task_id"), table_name="field_corrections", schema="review"
    )
    op.drop_table("field_corrections", schema="review")
