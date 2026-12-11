from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Identity, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class ContractAnalysis(Base):
    """One per extraction; the latest one of a document is current."""

    __tablename__ = "analyses"
    __table_args__ = {"schema": "contracts"}  # noqa: RUF012

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    document_id: Mapped[UUID] = mapped_column(index=True)
    extraction_id: Mapped[UUID] = mapped_column(unique=True)
    decision: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContractIssue(Base):
    __tablename__ = "issues"
    __table_args__ = {"schema": "contracts"}  # noqa: RUF012

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    analysis_id: Mapped[UUID] = mapped_column(
        ForeignKey("contracts.analyses.id", ondelete="CASCADE"), index=True
    )
    rule_code: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(10))
    field_path: Mapped[str | None] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB)


class RegisteredContract(Base):
    """An approved contract with the values the reviewer confirmed; invoices are checked
    against these."""

    __tablename__ = "contracts"
    __table_args__ = {"schema": "contracts"}  # noqa: RUF012

    document_id: Mapped[UUID] = mapped_column(primary_key=True)
    number: Mapped[str | None] = mapped_column(String(100))
    signed_date: Mapped[date | None] = mapped_column(Date)
    subject: Mapped[str | None] = mapped_column(Text)
    supplier_name: Mapped[str | None] = mapped_column(String(300))
    supplier_tax_key: Mapped[str | None] = mapped_column(String(50), index=True)
    supplier_name_key: Mapped[str | None] = mapped_column(String(300), index=True)
    customer_name: Mapped[str | None] = mapped_column(String(300))
    customer_tax_key: Mapped[str | None] = mapped_column(String(50))
    currency: Mapped[str | None] = mapped_column(String(3))
    total_amount: Mapped[Decimal | None] = mapped_column(Numeric)
    amount_includes_vat: Mapped[bool | None]
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, index=True)
    auto_renewal: Mapped[bool | None]
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ContractReminder(Base):
    """A reminder sent for a contract; one per threshold (days before the end date)."""

    __tablename__ = "reminders"
    __table_args__ = {"schema": "contracts"}  # noqa: RUF012

    document_id: Mapped[UUID] = mapped_column(primary_key=True)
    days_before: Mapped[int] = mapped_column(primary_key=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
