from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid7

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.export.domain import JobStatus
from app.modules.export.events import ExportRequested
from app.modules.export.models import ExportTarget
from app.modules.export.router import router
from app.modules.export.tests.factories import add_approved_document, add_job, add_target
from app.shared.db import get_session
from app.shared.outbox import OutboxMessage


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(router, prefix="/api")

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = test_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


WEBHOOK = {"kind": "webhook", "url": "https://erp.example.com/hook", "secret": "s3cret"}


async def create(client: AsyncClient, **body: Any) -> dict[str, Any]:
    response = await client.post(
        "/api/export-targets", json={"name": "ERP", "config": WEBHOOK} | body
    )
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


async def test_create_hides_secret(client: AsyncClient, session: AsyncSession) -> None:
    created = await create(client, name="  ERP  ")

    assert created["name"] == "ERP"
    assert created["enabled"] is True
    assert created["config"] == {
        "kind": "webhook",
        "url": "https://erp.example.com/hook",
        "has_secret": True,
    }
    stored = await session.get_one(ExportTarget, created["id"])
    assert stored.config["secret"] == "s3cret"
    listed = (await client.get("/api/export-targets")).json()
    assert listed == [created]


@pytest.mark.parametrize(
    "config",
    [
        {"kind": "webhook", "url": "ftp://erp.example.com"},
        {"kind": "webhook", "url": "not a url"},
        {"kind": "email", "url": "https://erp.example.com"},
    ],
)
async def test_create_rejects_bad_config(client: AsyncClient, config: dict[str, Any]) -> None:
    response = await client.post("/api/export-targets", json={"name": "ERP", "config": config})
    assert response.status_code == 422


async def test_update_keeps_secret_unless_sent(client: AsyncClient, session: AsyncSession) -> None:
    created = await create(client)
    url = f"/api/export-targets/{created['id']}"

    kept = await client.put(
        url,
        json={"name": "ERP 2", "enabled": False, "config": {"url": "https://new.example.com/"}},
    )
    assert kept.status_code == 200
    assert kept.json()["name"] == "ERP 2"
    assert kept.json()["enabled"] is False
    assert kept.json()["config"] == {
        "kind": "webhook",
        "url": "https://new.example.com/",
        "has_secret": True,
    }

    cleared = await client.put(
        url, json={"name": "ERP 2", "config": {"url": "https://new.example.com/", "secret": ""}}
    )
    assert cleared.json()["config"]["has_secret"] is False
    stored = await session.get_one(ExportTarget, created["id"])
    assert stored.config["secret"] is None


async def test_update_and_delete_unknown_target(client: AsyncClient) -> None:
    url = f"/api/export-targets/{uuid7()}"
    assert (await client.put(url, json={"name": "X", "config": WEBHOOK})).status_code == 404
    assert (await client.delete(url)).status_code == 404


async def test_delete(client: AsyncClient) -> None:
    created = await create(client)

    response = await client.delete(f"/api/export-targets/{created['id']}")

    assert response.status_code == 204
    assert (await client.get("/api/export-targets")).json() == []


async def test_target_with_jobs_cannot_be_deleted(
    client: AsyncClient, session: AsyncSession
) -> None:
    target = await add_target(session)
    await add_job(session, uuid7(), target)

    response = await client.delete(f"/api/export-targets/{target.id}")

    assert response.status_code == 409


async def test_list_exports(client: AsyncClient, session: AsyncSession) -> None:
    target = await add_target(session, name="ERP")
    document_id = await add_approved_document(session, filename="a.pdf")
    failed = await add_job(session, document_id, target, status=JobStatus.FAILED)
    other = await add_job(session, uuid7(), target, status=JobStatus.SUCCEEDED)

    everything = (await client.get("/api/exports")).json()
    assert everything["total"] == 2
    assert [item["id"] for item in everything["items"]] == [str(other.id), str(failed.id)]
    assert everything["items"][0]["filename"] is None

    only_failed = (await client.get("/api/exports", params={"status": "failed"})).json()
    [item] = only_failed["items"]
    assert item["id"] == str(failed.id)
    assert item["filename"] == "a.pdf"
    assert item["target_name"] == "ERP"
    assert item["status"] == "failed"

    by_document = (
        await client.get("/api/exports", params={"document_id": str(document_id)})
    ).json()
    assert [i["id"] for i in by_document["items"]] == [str(failed.id)]


async def test_retry_failed_job(client: AsyncClient, session: AsyncSession) -> None:
    document_id = await add_approved_document(session)
    job = await add_job(session, document_id, await add_target(session), status=JobStatus.FAILED)
    job.error = "HTTP 500"
    await session.flush()

    response = await client.post(f"/api/exports/{job.id}/retry")

    assert response.status_code == 202
    assert response.json()["status"] == "pending"
    assert response.json()["error"] is None
    messages = await session.scalars(
        select(OutboxMessage).where(OutboxMessage.event_type == ExportRequested.event_type)
    )
    assert [m.payload["job_id"] for m in messages] == [str(job.id)]


@pytest.mark.parametrize("status", [JobStatus.PENDING, JobStatus.SUCCEEDED])
async def test_retry_requires_failed_job(
    client: AsyncClient, session: AsyncSession, status: JobStatus
) -> None:
    job = await add_job(session, uuid7(), await add_target(session), status=status)

    response = await client.post(f"/api/exports/{job.id}/retry")

    assert response.status_code == 409


async def test_retry_unknown_job(client: AsyncClient) -> None:
    assert (await client.post(f"/api/exports/{uuid7()}/retry")).status_code == 404
