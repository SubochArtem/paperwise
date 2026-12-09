from uuid import uuid7

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models import Document
from app.modules.identity.public import CurrentUser, Role

LIMIT = 20
PDF = b"%PDF-1.7\n%%EOF\n"


@pytest.fixture
async def current(session: AsyncSession) -> CurrentUser:
    user = CurrentUser(id=uuid7(), email="demo@example.com", role=Role.DEMO)
    # documents may not import identity models, so the demo user is inserted with raw SQL.
    await session.execute(
        text(
            "INSERT INTO identity.users (id, email, role, documents_uploaded)"
            " VALUES (:id, :email, 'demo', :used)"
        ),
        {"id": user.id, "email": user.email, "used": LIMIT - 1},
    )
    return user


async def upload(client: AsyncClient, data: bytes) -> int:
    response = await client.post("/api/documents", files={"file": ("a.pdf", data, "text/plain")})
    return response.status_code


async def used(session: AsyncSession, user: CurrentUser) -> int:
    query = text("SELECT documents_uploaded FROM identity.users WHERE id = :id")
    return int(await session.scalar(query, {"id": user.id}) or 0)


async def test_demo_user_is_stopped_at_the_quota_and_duplicates_are_free(
    client: AsyncClient, session: AsyncSession, current: CurrentUser
) -> None:
    assert await upload(client, PDF) == 201
    assert await used(session, current) == LIMIT
    assert await upload(client, PDF) == 200

    assert await upload(client, PDF + b"other") == 403
    assert await used(session, current) == LIMIT
    assert await session.scalar(select(func.count()).select_from(Document)) == 1
