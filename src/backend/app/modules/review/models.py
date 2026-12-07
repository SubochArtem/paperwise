from datetime import datetime
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import DateTime, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class ReviewTask(Base):
    __tablename__ = "review_tasks"
    __table_args__ = (
        # At most one open task per document, even if two routing events race.
        Index(
            "uq_review_tasks_pending_document_id",
            "document_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        {"schema": "review"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    document_id: Mapped[UUID] = mapped_column(index=True)
    extraction_id: Mapped[UUID]
    validation_run_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApprovedDocument(Base):
    __tablename__ = "approved_documents"
    __table_args__ = {"schema": "review"}  # noqa: RUF012

    document_id: Mapped[UUID] = mapped_column(primary_key=True)
    extraction_id: Mapped[UUID]
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
    counterparty_id: Mapped[UUID | None]
    # SYSTEM_APPROVER for auto-approvals, otherwise the user id.
    approved_by: Mapped[str] = mapped_column(String(100))
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
