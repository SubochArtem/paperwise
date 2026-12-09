from collections.abc import AsyncIterator
from uuid import uuid7

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.router import router
from app.modules.identity.public import CurrentUser, Role, current_user
from app.shared.config import Settings
from app.shared.db import get_session

STAFF = CurrentUser(id=uuid7(), email="staff@example.com", role=Role.ADMIN)


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.state.settings = Settings(app_env="test")
    app.include_router(router, prefix="/api")

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[current_user] = lambda: STAFF
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_defaults_to_environment_setting(client: AsyncClient) -> None:
    response = await client.get("/api/extraction/settings")

    assert response.json() == {"supplier_memory": True}


async def test_update_is_stored(client: AsyncClient) -> None:
    assert (
        await client.put("/api/extraction/settings", json={"supplier_memory": False})
    ).status_code == 200
    assert (await client.get("/api/extraction/settings")).json() == {"supplier_memory": False}

    await client.put("/api/extraction/settings", json={"supplier_memory": True})
    assert (await client.get("/api/extraction/settings")).json() == {"supplier_memory": True}
