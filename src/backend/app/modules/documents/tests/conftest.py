from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.router import router
from app.modules.documents.tests.fakes import InMemoryFileStorage
from app.shared.config import Settings
from app.shared.db import get_session

MAX_UPLOAD_BYTES = 1024


@pytest.fixture
def storage() -> InMemoryFileStorage:
    return InMemoryFileStorage()


@pytest.fixture
async def client(session: AsyncSession, storage: InMemoryFileStorage) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.settings = Settings(app_env="test", max_upload_bytes=MAX_UPLOAD_BYTES)
    app.state.file_storage = storage

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = test_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
