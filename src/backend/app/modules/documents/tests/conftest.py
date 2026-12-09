from collections.abc import AsyncIterator
from uuid import uuid7

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.router import router
from app.modules.documents.tests.fakes import InMemoryFileStorage
from app.modules.identity.public import CurrentUser, Role, current_user
from app.shared.config import Settings
from app.shared.db import get_session

MAX_UPLOAD_BYTES = 1024
ADMIN = CurrentUser(id=uuid7(), email="admin@example.com", role=Role.ADMIN)


@pytest.fixture
def storage() -> InMemoryFileStorage:
    return InMemoryFileStorage()


@pytest.fixture
def current() -> CurrentUser:
    return ADMIN


@pytest.fixture
def settings() -> Settings:
    return Settings(app_env="test", max_upload_bytes=MAX_UPLOAD_BYTES)


@pytest.fixture
async def client(
    session: AsyncSession, storage: InMemoryFileStorage, current: CurrentUser, settings: Settings
) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.settings = settings
    app.state.file_storage = storage

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[current_user] = lambda: current
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
