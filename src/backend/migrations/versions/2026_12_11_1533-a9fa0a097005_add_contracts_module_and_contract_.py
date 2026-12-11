"""add contracts module and contract review fields

Revision ID: a9fa0a097005
Revises: 1c2e117412bb
Create Date: 2026-12-11 15:33:32.783604
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a9fa0a097005"
down_revision: str | Sequence[str] | None = "1c2e117412bb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA IF NOT EXISTS "contracts"')
    op.create_table(
        "analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("extraction_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analyses")),
        sa.UniqueConstraint("extraction_id", name=op.f("uq_analyses_extraction_id")),
        schema="contracts",
    )
    op.create_index(
        op.f("ix_contracts_analyses_document_id"),
        "analyses",
        ["document_id"],
        unique=False,
        schema="contracts",
    )
    op.create_table(
        "contracts",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.String(length=100), nullable=True),
        sa.Column("signed_date", sa.Date(), nullable=True),
        sa.Column("subject", sa.Text(), nullable=True),
        sa.Column("supplier_name", sa.String(length=300), nullable=True),
        sa.Column("supplier_tax_key", sa.String(length=50), nullable=True),
        sa.Column("supplier_name_key", sa.String(length=300), nullable=True),
        sa.Column("customer_name", sa.String(length=300), nullable=True),
        sa.Column("customer_tax_key", sa.String(length=50), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("total_amount", sa.Numeric(), nullable=True),
        sa.Column("amount_includes_vat", sa.Boolean(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("auto_renewal", sa.Boolean(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("document_id", name=op.f("pk_contracts")),
        schema="contracts",
    )
    op.create_index(
        op.f("ix_contracts_contracts_end_date"),
        "contracts",
        ["end_date"],
        unique=False,
        schema="contracts",
    )
    op.create_index(
        op.f("ix_contracts_contracts_supplier_name_key"),
        "contracts",
        ["supplier_name_key"],
        unique=False,
        schema="contracts",
    )
    op.create_index(
        op.f("ix_contracts_contracts_supplier_tax_key"),
        "contracts",
        ["supplier_tax_key"],
        unique=False,
        schema="contracts",
    )
    op.create_table(
        "issues",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("rule_code", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("field_path", sa.String(length=200), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["contracts.analyses.id"],
            name=op.f("fk_issues_analysis_id_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issues")),
        schema="contracts",
    )
    op.create_index(
        op.f("ix_contracts_issues_analysis_id"),
        "issues",
        ["analysis_id"],
        unique=False,
        schema="contracts",
    )
    op.add_column(
        "approved_documents",
        sa.Column("doc_type", sa.String(length=50), server_default="invoice", nullable=False),
        schema="review",
    )
    op.add_column(
        "review_tasks", sa.Column("contract_analysis_id", sa.Uuid(), nullable=True), schema="review"
    )
    op.alter_column(
        "review_tasks", "validation_run_id", existing_type=sa.UUID(), nullable=True, schema="review"
    )


def downgrade() -> None:
    # Fails while review tasks of contracts exist: they have no validation run.
    op.alter_column(
        "review_tasks",
        "validation_run_id",
        existing_type=sa.UUID(),
        nullable=False,
        schema="review",
    )
    op.drop_column("review_tasks", "contract_analysis_id", schema="review")
    op.drop_column("approved_documents", "doc_type", schema="review")
    op.drop_index(op.f("ix_contracts_issues_analysis_id"), table_name="issues", schema="contracts")
    op.drop_table("issues", schema="contracts")
    op.drop_index(
        op.f("ix_contracts_contracts_supplier_tax_key"), table_name="contracts", schema="contracts"
    )
    op.drop_index(
        op.f("ix_contracts_contracts_supplier_name_key"), table_name="contracts", schema="contracts"
    )
    op.drop_index(
        op.f("ix_contracts_contracts_end_date"), table_name="contracts", schema="contracts"
    )
    op.drop_table("contracts", schema="contracts")
    op.drop_index(
        op.f("ix_contracts_analyses_document_id"), table_name="analyses", schema="contracts"
    )
    op.drop_table("analyses", schema="contracts")
    op.execute('DROP SCHEMA IF EXISTS "contracts"')
