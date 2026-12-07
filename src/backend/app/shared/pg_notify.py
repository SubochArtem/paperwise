import asyncio
import contextlib
from collections import defaultdict
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from typing import Annotated, cast

import asyncpg
import structlog
from fastapi import Depends, Request
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# Postgres rejects NOTIFY payloads of 8000 bytes or more.
MAX_PAYLOAD_BYTES = 7999


async def notify(session: AsyncSession, channel: str, payload: str) -> None:
    """Queues a notification that Postgres delivers only if the caller's transaction commits."""
    if len(payload.encode()) > MAX_PAYLOAD_BYTES:
        raise ValueError("NOTIFY payload is too large")
    await session.execute(select(func.pg_notify(channel, payload)))


class Subscription:
    """Ends when the subscriber falls behind or the listener reconnects: notifications may have
    been lost, so the client has to reconnect and reload its state."""

    def __init__(self, max_pending: int) -> None:
        self._queue: asyncio.Queue[str | None] = asyncio.Queue()
        self._max_pending = max_pending
        self._closed = False

    def push(self, payload: str) -> None:
        if self._closed:
            return
        if self._queue.qsize() >= self._max_pending:
            self.close()
            return
        self._queue.put_nowait(payload)

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._queue.put_nowait(None)

    def __aiter__(self) -> Subscription:
        return self

    async def __anext__(self) -> str:
        payload = await self._queue.get()
        if payload is None:
            raise StopAsyncIteration
        return payload


class PgListener:
    """One LISTEN connection per process, fanned out to in-process subscribers."""

    def __init__(
        self,
        database_url: str,
        channels: Iterable[str],
        *,
        max_pending: int = 1000,
        reconnect_delay: float = 1.0,
    ) -> None:
        self._dsn = make_url(database_url).set(drivername="postgresql")
        self._channels = tuple(channels)
        self._max_pending = max_pending
        self._reconnect_delay = reconnect_delay
        self._subscriptions: defaultdict[str, set[Subscription]] = defaultdict(set)
        self._connected = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="pg-listener")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self._close_all()

    async def wait_connected(self) -> None:
        await self._connected.wait()

    @asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[Subscription]:
        if channel not in self._channels:
            raise ValueError(f"Not listening on channel {channel!r}")
        subscription = Subscription(self._max_pending)
        self._subscriptions[channel].add(subscription)
        try:
            yield subscription
        finally:
            self._subscriptions[channel].discard(subscription)
            subscription.close()

    async def _run(self) -> None:
        while True:
            try:
                await self._listen()
            except (OSError, asyncpg.PostgresError) as exc:
                logger.warning("pg_listener_failed", error=repr(exc))
            await asyncio.sleep(self._reconnect_delay)

    async def _listen(self) -> None:
        connection = await asyncpg.connect(self._dsn.render_as_string(hide_password=False))
        lost = asyncio.Event()
        connection.add_termination_listener(lambda _: lost.set())
        try:
            for channel in self._channels:
                await connection.add_listener(channel, self._on_notification)
            self._connected.set()
            logger.info("pg_listener_connected", channels=self._channels)
            await lost.wait()
            logger.warning("pg_listener_connection_lost")
        finally:
            self._connected.clear()
            self._close_all()
            if not connection.is_closed():
                await connection.close()

    def _on_notification(
        self, _connection: object, _pid: int, channel: str, payload: object
    ) -> None:
        for subscription in self._subscriptions[channel]:
            subscription.push(str(payload))

    def _close_all(self) -> None:
        for subscriptions in self._subscriptions.values():
            for subscription in subscriptions:
                subscription.close()


def get_pg_listener(request: Request) -> PgListener:
    return cast(PgListener, request.app.state.pg_listener)


PgListenerDep = Annotated[PgListener, Depends(get_pg_listener)]
