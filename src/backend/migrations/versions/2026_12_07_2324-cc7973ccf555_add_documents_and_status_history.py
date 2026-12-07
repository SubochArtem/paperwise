"""add documents and status history

Revision ID: cc7973ccf555
Revises: cf2f1c2cb2f1
Create Date: 2026-12-07 23:24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "cc7973ccf555"
down_revision: str | Sequence[str] | None = "cf2f1c2cb2f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("file_key", sa.String(length=200), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("source_ref", sa.String(length=500), nullable=True),
        sa.Column("doc_type", sa.String(length=50), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
        sa.UniqueConstraint("file_hash", name=op.f("uq_documents_file_hash")),
        schema="documents",
    )
    op.create_index(
        op.f("ix_documents_documents_created_at"),
        "documents",
        ["created_at"],
        unique=False,
        schema="documents",
    )
    op.create_index(
        op.f("ix_documents_documents_status"),
        "documents",
        ["status"],
        unique=False,
        schema="documents",
    )
    op.create_table(
        "status_history",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.String(length=20), nullable=True),
        sa.Column("to_status", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.String(length=1000), nullable=True),
        sa.Column(
            "at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.documents.id"],
            name=op.f("fk_status_history_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_status_history")),
        schema="documents",
    )
    op.create_index(
        op.f("ix_documents_status_history_document_id"),
        "status_history",
        ["document_id"],
        unique=False,
        schema="documents",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_documents_status_history_document_id"),
        table_name="status_history",
        schema="documents",
    )
    op.drop_table("status_history", schema="documents")
    op.drop_index(op.f("ix_documents_documents_status"), table_name="documents", schema="documents")
    op.drop_index(
        op.f("ix_documents_documents_created_at"), table_name="documents", schema="documents"
    )
    op.drop_table("documents", schema="documents")
