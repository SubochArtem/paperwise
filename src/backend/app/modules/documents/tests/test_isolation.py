from collections.abc import AsyncIterator
from uuid import UUID, uuid7

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models import Document
from app.modules.documents.public import get_visible_document, visible_document_ids
from app.modules.documents.router import router
from app.modules.documents.tests.fakes import InMemoryFileStorage
from app.modules.identity.public import CurrentUser, Role, current_user
from app.shared.config import Settings
from app.shared.db import get_session

PDF = b"%PDF-1.7\n%%EOF\n"
DEMO = CurrentUser(id=uuid7(), email="demo@example.com", role=Role.DEMO)
OTHER_DEMO = CurrentUser(id=uuid7(), email="other@example.com", role=Role.DEMO)
STAFF = CurrentUser(id=uuid7(), email="staff@example.com", role=Role.REVIEWER)


@pytest.fixture
async def clients(
    session: AsyncSession, storage: InMemoryFileStorage
) -> AsyncIterator[dict[str, AsyncClient]]:
    for user in (DEMO, OTHER_DEMO):
        # Uploads count the demo quota, which needs the identity row (raw SQL: no models).
        await session.execute(
            text("INSERT INTO identity.users (id, email, role) VALUES (:id, :email, 'demo')"),
            {"id": user.id, "email": user.email},
        )
    result = {}
    for user in (DEMO, OTHER_DEMO, STAFF):
        app = FastAPI()
        app.include_router(router, prefix="/api")
        app.state.settings = Settings(app_env="test")
        app.state.file_storage = storage

        async def test_session() -> AsyncIterator[AsyncSession]:
            yield session

        app.dependency_overrides[get_session] = test_session
        app.dependency_overrides[current_user] = lambda user=user: user
        result[user.email] = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    yield result
    for client in result.values():
        await client.aclose()


async def upload(client: AsyncClient, data: bytes = PDF) -> tuple[int, str]:
    response = await client.post("/api/documents", files={"file": ("a.pdf", data, "text/plain")})
    return response.status_code, response.json()["id"]


async def listed(client: AsyncClient) -> list[str]:
    return [item["id"] for item in (await client.get("/api/documents")).json()["items"]]


async def test_demo_users_see_only_their_documents_and_staff_see_all(
    clients: dict[str, AsyncClient], session: AsyncSession
) -> None:
    demo, other, staff = (clients[u.email] for u in (DEMO, OTHER_DEMO, STAFF))
    _, own_id = await upload(demo)
    _, other_id = await upload(other, PDF + b"other")
    _, staff_id = await upload(staff, PDF + b"staff")

    assert await listed(demo) == [own_id]
    assert set(await listed(staff)) == {own_id, other_id, staff_id}
    for path in (f"/api/documents/{other_id}", f"/api/documents/{staff_id}/file"):
        assert (await demo.get(path)).status_code == 404
    assert (await demo.get(f"/api/documents/{own_id}/file")).status_code == 200
    assert (await staff.get(f"/api/documents/{own_id}")).status_code == 200

    rows = await session.execute(select(Document.id, Document.owner_id))
    owners = {document_id: owner_id for document_id, owner_id in rows}
    assert {str(k): v for k, v in owners.items()} == {
        own_id: DEMO.id,
        other_id: OTHER_DEMO.id,
        staff_id: None,
    }


async def test_duplicates_are_detected_per_owner(clients: dict[str, AsyncClient]) -> None:
    demo, other, staff = (clients[u.email] for u in (DEMO, OTHER_DEMO, STAFF))

    first = await upload(demo)
    assert await upload(demo) == (200, first[1])
    second = await upload(other)
    assert second[0] == 201
    assert second[1] != first[1]
    assert (await upload(staff))[0] == 201
    assert (await upload(staff))[0] == 200


async def test_public_visibility_helpers(
    clients: dict[str, AsyncClient], session: AsyncSession
) -> None:
    _, own_id = await upload(clients[DEMO.email])
    _, staff_id = await upload(clients[STAFF.email], PDF + b"staff")
    assert await get_visible_document(session, DEMO, UUID(staff_id)) is None
    assert await get_visible_document(session, STAFF, UUID(staff_id)) is not None
    assert visible_document_ids(STAFF) is None
    visible = visible_document_ids(DEMO)
    assert visible is not None
    count = select(func.count()).select_from(Document).where(Document.id.in_(visible))
    assert await session.scalar(count) == 1
    assert (await get_visible_document(session, DEMO, UUID(own_id))) is not None
