from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class ValidationRun(Base):
    __tablename__ = "validation_runs"
    __table_args__ = {"schema": "validation"}  # noqa: RUF012

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    document_id: Mapped[UUID] = mapped_column(index=True)
    extraction_id: Mapped[UUID] = mapped_column(unique=True)
    decision: Mapped[str] = mapped_column(String(20))
    counterparty_id: Mapped[UUID | None]
    # Normalized invoice key, kept for duplicate and amount-anomaly checks of later documents.
    doc_type: Mapped[str | None] = mapped_column(String(50))
    supplier_key: Mapped[str | None] = mapped_column(String(300), index=True)
    number_key: Mapped[str | None] = mapped_column(String(100), index=True)
    currency: Mapped[str | None] = mapped_column(String(3))
    gross_total: Mapped[Decimal | None] = mapped_column(Numeric)
    net_total: Mapped[Decimal | None] = mapped_column(Numeric)
    # The contract in force the invoice was matched to; sums under it are checked against
    # the contract price.
    contract_document_id: Mapped[UUID | None] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ValidationIssue(Base):
    __tablename__ = "validation_issues"
    __table_args__ = {"schema": "validation"}  # noqa: RUF012

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("validation.validation_runs.id", ondelete="CASCADE"), index=True
    )
    rule_code: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(10))
    field_path: Mapped[str | None] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB)
