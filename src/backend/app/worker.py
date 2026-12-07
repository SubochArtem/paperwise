from datetime import timedelta
from typing import Any
from uuid import UUID

import structlog
from arq import Retry, cron, func
from arq.connections import ArqRedis, RedisSettings
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.shared.config import get_settings
from app.shared.db import create_engine, create_session_factory
from app.shared.events import EventRegistry
from app.shared.logging import configure_logging
from app.shared.outbox import dispatch_pending, handle_event

logger = structlog.get_logger(__name__)

HANDLE_EVENT_MAX_TRIES = 8
MAX_RETRY_DELAY = timedelta(minutes=5)


def build_registry() -> EventRegistry:
    return EventRegistry()


def retry_delay(job_try: int) -> timedelta:
    return min(timedelta(seconds=2**job_try), MAX_RETRY_DELAY)


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings)
    engine = create_engine(settings.database_url)
    ctx["engine"] = engine
    ctx["session_factory"] = create_session_factory(engine)
    ctx["registry"] = build_registry()


async def shutdown(ctx: dict[str, Any]) -> None:
    await ctx["engine"].dispose()


async def dispatch_outbox(ctx: dict[str, Any]) -> int:
    redis: ArqRedis = ctx["redis"]
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]

    async def enqueue(consumer: str, event_id: UUID) -> None:
        # A deterministic job id makes arq drop duplicates if a dispatch is repeated.
        await redis.enqueue_job(
            "handle_event", consumer, str(event_id), _job_id=f"event:{event_id}:{consumer}"
        )

    async with session_factory() as session:
        return await dispatch_pending(session, ctx["registry"], enqueue)


async def handle_event_job(ctx: dict[str, Any], consumer: str, event_id: str) -> bool:
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    job_try: int = ctx["job_try"]
    log = logger.bind(consumer=consumer, event_id=event_id, job_try=job_try)
    try:
        async with session_factory() as session:
            return await handle_event(session, ctx["registry"], consumer, UUID(event_id))
    except Exception as exc:
        if job_try >= HANDLE_EVENT_MAX_TRIES:
            log.exception("event_consumer_gave_up")
            raise
        log.warning("event_consumer_failed", error=repr(exc))
        raise Retry(defer=retry_delay(job_try)) from exc


HANDLE_EVENT = func(handle_event_job, name="handle_event", max_tries=HANDLE_EVENT_MAX_TRIES)


class WorkerSettings:
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    functions = (HANDLE_EVENT,)
    cron_jobs = (cron(dispatch_outbox, second=set(range(60)), run_at_startup=True),)
    on_startup = startup
    on_shutdown = shutdown
