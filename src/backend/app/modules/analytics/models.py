from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class DocumentMetric(Base):
    """One row per finished document (approved or rejected), written by event consumers."""

    __tablename__ = "document_metrics"
    __table_args__ = (
        Index("ix_document_metrics_finished_at", "finished_at"),
        {"schema": "analytics"},
    )

    document_id: Mapped[UUID] = mapped_column(primary_key=True)
    outcome: Mapped[str] = mapped_column(String(20))
    auto_approved: Mapped[bool] = mapped_column(Boolean)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Wall time from receipt to the decision; includes the wait for a human on reviewed documents.
    processing_ms: Mapped[int]
    corrections_count: Mapped[int]
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
