import asyncio
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.shared.pg_notify import MAX_PAYLOAD_BYTES, PgListener, Subscription, notify

CHANNEL = "test_channel"


@pytest.fixture
async def listener(database_url: str, engine: AsyncEngine) -> AsyncIterator[PgListener]:
    listener = PgListener(database_url, [CHANNEL], max_pending=3, reconnect_delay=0.05)
    await listener.start()
    async with asyncio.timeout(5):
        await listener.wait_connected()
    yield listener
    await listener.stop()


async def send(engine: AsyncEngine, payload: str, *, commit: bool = True) -> None:
    async with AsyncSession(engine) as session:
        await notify(session, CHANNEL, payload)
        if commit:
            await session.commit()
        else:
            await session.rollback()


async def receive(subscription: Subscription) -> str:
    async with asyncio.timeout(5):
        return await anext(subscription)


async def test_delivers_committed_notifications(listener: PgListener, engine: AsyncEngine) -> None:
    async with listener.subscribe(CHANNEL) as first, listener.subscribe(CHANNEL) as second:
        await send(engine, "rolled back", commit=False)
        await send(engine, "committed")

        assert await receive(first) == "committed"
        assert await receive(second) == "committed"


async def test_lagging_subscriber_is_closed(listener: PgListener, engine: AsyncEngine) -> None:
    async with listener.subscribe(CHANNEL) as subscription:
        for i in range(5):
            await send(engine, str(i))
        await asyncio.sleep(0.2)

        assert [payload async for payload in subscription] == ["0", "1", "2"]


async def test_reconnects_and_closes_subscriptions_on_connection_loss(
    listener: PgListener, engine: AsyncEngine
) -> None:
    async with listener.subscribe(CHANNEL) as subscription:
        async with engine.connect() as connection:
            await connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE query LIKE 'LISTEN%' AND pid <> pg_backend_pid()"
                )
            )
        async with asyncio.timeout(5):
            assert [payload async for payload in subscription] == []

    async with asyncio.timeout(5):
        await listener.wait_connected()
    async with listener.subscribe(CHANNEL) as subscription:
        await send(engine, "after reconnect")
        assert await receive(subscription) == "after reconnect"


async def test_subscribe_to_unknown_channel_fails(listener: PgListener) -> None:
    with pytest.raises(ValueError, match="other"):
        async with listener.subscribe("other"):
            pass


async def test_rejects_too_large_payload(session: AsyncSession) -> None:
    with pytest.raises(ValueError, match="too large"):
        await notify(session, CHANNEL, "x" * (MAX_PAYLOAD_BYTES + 1))
