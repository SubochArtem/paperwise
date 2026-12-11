from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class RunStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class GroupMetrics(BaseModel):
    samples: int
    field_accuracy: float | None
    exact_match_rate: float
    stp_rate: float


class RunSummary(BaseModel):
    samples: int
    failed: int
    doc_type_accuracy: float
    # Correct fields / all fields over the whole run (fields null on both sides are not counted).
    field_accuracy: float | None
    exact_match_rate: float
    stp_rate: float
    # STP the rules allow on perfectly extracted data: the ceiling for stp_rate.
    expected_stp_rate: float
    # Auto-approved with wrong data: the errors validation did not catch.
    unsafe_auto: int
    expected_issues: int
    detected_issues: int
    issue_recall: float | None
    missed_issues: dict[str, int]
    # Raised on extracted data but not on the ground truth; absent in runs before contracts.
    unexpected_issues: dict[str, int] = {}
    field_errors: dict[str, int]
    total_cost: Decimal | None
    cost_per_document: Decimal | None
    latency_ms_mean: int | None
    latency_ms_p95: int | None
    by_variant: dict[str, GroupMetrics]


class FieldError(BaseModel):
    path: str
    expected: str | None
    actual: str | None


class EvalRunOut(BaseModel):
    id: UUID
    dataset: str
    dataset_options: dict[str, Any]
    model: str
    prompt_version: str
    label: str | None
    status: RunStatus
    sample_count: int
    summary: RunSummary | None
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class EvalResultOut(BaseModel):
    sample_id: str
    file: str
    attributes: dict[str, Any]
    expected_doc_type: str
    doc_type: str | None
    input_mode: str | None
    fields_total: int
    field_accuracy: float | None
    exact_match: bool
    field_errors: list[FieldError]
    expected_issues: list[str]
    issues: list[str]
    missed_issues: list[str]
    unexpected_issues: list[str]
    decision: str | None
    expected_decision: str
    model: str | None
    tokens_in: int | None
    tokens_cached: int | None
    tokens_out: int | None
    cost: Decimal | None
    latency_ms: int | None
    error: str | None


class EvalRunDetail(EvalRunOut):
    results: list[EvalResultOut]
