from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.counterparties import public
from app.modules.counterparties.router import router
from app.shared.db import get_session


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(router, prefix="/api")

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = test_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def create(client: AsyncClient, **body: Any) -> dict[str, Any]:
    response = await client.post("/api/counterparties", json=body)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


async def test_create_and_get(client: AsyncClient) -> None:
    created = await create(
        client, name='  ООО  "Ромашка" ', tax_id=" 7707083893 ", aliases=["Romashka", "Ромашка"]
    )

    assert created["name"] == 'ООО "Ромашка"'
    assert created["tax_id"] == "7707083893"
    assert created["aliases"] == ["Romashka"]
    response = await client.get(f"/api/counterparties/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


async def test_create_rejects_blank_name(client: AsyncClient) -> None:
    response = await client.post("/api/counterparties", json={"name": "  "})
    assert response.status_code == 422


async def test_tax_id_is_unique_after_normalization(client: AsyncClient) -> None:
    await create(client, name="Ромашка", tax_id="7707083893")

    response = await client.post(
        "/api/counterparties", json={"name": "Другая", "tax_id": "7707-083-893"}
    )

    assert response.status_code == 409


async def test_list_search_and_paging(client: AsyncClient) -> None:
    await create(client, name="Ромашка", tax_id="7707083893")
    await create(client, name="Acme", aliases=["Акме Рус"])
    await create(client, name="Василёк")

    page = (await client.get("/api/counterparties", params={"limit": 2})).json()
    assert page["total"] == 3
    assert [c["name"] for c in page["items"]] == ["Acme", "Василёк"]

    async def search(q: str) -> list[str]:
        response = await client.get("/api/counterparties", params={"q": q})
        return [c["name"] for c in response.json()["items"]]

    assert await search("ромаш") == ["Ромашка"]
    assert await search("770708") == ["Ромашка"]
    assert await search("акме") == ["Acme"]
    assert await search("%") == []


async def test_update(client: AsyncClient, session: AsyncSession) -> None:
    created = await create(client, name="Ромашка")
    other = await create(client, name="Acme", tax_id="7707083893")

    conflict = await client.put(
        f"/api/counterparties/{created['id']}", json={"name": "Ромашка", "tax_id": "7707083893"}
    )
    assert conflict.status_code == 409
    same_tax_id = await client.put(
        f"/api/counterparties/{other['id']}", json={"name": "Acme Inc", "tax_id": "7707083893"}
    )
    assert same_tax_id.status_code == 200

    response = await client.put(
        f"/api/counterparties/{created['id']}",
        json={"name": "Ромашка", "tax_id": "500100732259", "aliases": ["Chamomile"]},
    )

    assert response.status_code == 200
    assert response.json()["aliases"] == ["Chamomile"]
    found = await public.match(session, "Chamomile Ltd", None)
    assert found is not None
    assert str(found.counterparty_id) == created["id"]


async def test_delete(client: AsyncClient) -> None:
    created = await create(client, name="Ромашка")

    assert (await client.delete(f"/api/counterparties/{created['id']}")).status_code == 204
    assert (await client.get(f"/api/counterparties/{created['id']}")).status_code == 404
    assert (await client.delete(f"/api/counterparties/{created['id']}")).status_code == 404


async def test_public_match(client: AsyncClient, session: AsyncSession) -> None:
    romashka = await create(client, name="Ромашка", tax_id="7707083893")
    await create(client, name="Acme")

    by_tax = await public.match(session, "Неизвестно", "7707083893")
    by_name = await public.match(session, "ACME LLC", "1234567890")

    assert by_tax is not None
    assert (str(by_tax.counterparty_id), by_tax.method) == (romashka["id"], "tax_id")
    assert by_name is not None
    assert (by_name.name, by_name.method, by_name.tax_id_conflict) == ("Acme", "name", False)
    assert await public.match(session, "Василёк", None) is None
