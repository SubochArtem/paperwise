from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import create_app
from app.shared import health
from app.shared.config import Settings
from app.shared.db import get_session
from app.shared.outbox import OutboxMessage


async def test_health_returns_ok() -> None:
    app = create_app(Settings(app_env="test"))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(health.router, prefix="/api")
    app.state.settings = Settings(app_env="test", outbox_max_lag_seconds=300)

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = test_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_ready_reports_outbox(client: AsyncClient) -> None:
    response = await client.get("/api/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": True,
        "outbox": {"pending": 0, "failing": 0, "oldest_pending_age_seconds": None},
        "problems": [],
    }


async def test_ready_fails_when_outbox_lags(client: AsyncClient, session: AsyncSession) -> None:
    session.add(
        OutboxMessage(
            id=uuid4(),
            event_type="test.Stuck",
            payload={},
            created_at=datetime.now(UTC) - timedelta(minutes=10),
        )
    )
    await session.commit()

    response = await client.get("/api/health/ready")

    assert response.status_code == 503
    assert response.json()["problems"] == ["outbox_lag"]
