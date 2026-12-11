from typing import Literal

import structlog
from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.shared.config import SettingsDep
from app.shared.db import SessionDep
from app.shared.outbox import outbox_stats

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]


class OutboxHealth(BaseModel):
    pending: int
    failing: int
    oldest_pending_age_seconds: float | None


class ReadinessResponse(BaseModel):
    status: Literal["ok", "failing"]
    database: bool
    outbox: OutboxHealth | None
    problems: list[str]


@router.get("/health")
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/health/ready",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def ready(
    session: SessionDep, settings: SettingsDep, response: Response
) -> ReadinessResponse:
    """For uptime monitors: fails if the DB is down or the worker stopped dispatching events."""
    try:
        stats = await outbox_stats(session)
    except (SQLAlchemyError, OSError) as error:
        logger.warning("readiness_database_failed", error=repr(error))
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(
            status="failing", database=False, outbox=None, problems=["database"]
        )
    problems = []
    age = stats.oldest_pending_age_seconds
    if age is not None and age > settings.outbox_max_lag_seconds:
        problems.append("outbox_lag")
    if problems:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="failing" if problems else "ok",
        database=True,
        outbox=OutboxHealth(
            pending=stats.pending, failing=stats.failing, oldest_pending_age_seconds=age
        ),
        problems=problems,
    )
