from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class EvalRun(Base):
    __tablename__ = "eval_runs"
    __table_args__ = {"schema": "evals"}  # noqa: RUF012

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    dataset: Mapped[str] = mapped_column(String(200))
    dataset_options: Mapped[dict[str, Any]] = mapped_column(JSONB)
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(50))
    label: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20))
    sample_count: Mapped[int]
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EvalResult(Base):
    __tablename__ = "eval_results"
    __table_args__ = (UniqueConstraint("run_id", "sample_id"), {"schema": "evals"})

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("evals.eval_runs.id", ondelete="CASCADE"))
    sample_id: Mapped[str] = mapped_column(String(100))
    file: Mapped[str] = mapped_column(String(500))
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB)
    expected_doc_type: Mapped[str] = mapped_column(String(50))
    doc_type: Mapped[str | None] = mapped_column(String(50))
    input_mode: Mapped[str | None] = mapped_column(String(20))
    fields_total: Mapped[int]
    field_accuracy: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    exact_match: Mapped[bool]
    field_errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    expected_issues: Mapped[list[str]] = mapped_column(ARRAY(String(50)))
    issues: Mapped[list[str]] = mapped_column(ARRAY(String(50)))
    missed_issues: Mapped[list[str]] = mapped_column(ARRAY(String(50)))
    unexpected_issues: Mapped[list[str]] = mapped_column(
        ARRAY(String(50)), server_default="{}", default=list
    )
    decision: Mapped[str | None] = mapped_column(String(20))
    expected_decision: Mapped[str] = mapped_column(String(20))
    data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    model: Mapped[str | None] = mapped_column(String(100))
    tokens_in: Mapped[int | None]
    tokens_cached: Mapped[int | None]
    tokens_out: Mapped[int | None]
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    latency_ms: Mapped[int | None]
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
