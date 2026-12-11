import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid7

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.contracts.events import ContractAnalyzed
from app.modules.review.domain import SYSTEM_APPROVER
from app.modules.review.events import DocumentApproved, ReviewRequired
from app.modules.review.features.route_document import route_contract
from app.modules.review.models import ApprovedDocument, FieldCorrection, ReviewTask
from app.modules.review.public import (
    approved_documents_between,
    get_approved_contract,
    get_approved_document,
)
from app.modules.review.tests.test_review_api import (
    INVOICE,
    REVIEWER,
    client_for,
    pending_review,
    published,
)

CONTRACT: dict[str, Any] = {
    "number": "17/2026",
    "supplier": {"role": "Исполнитель", "name": "ООО «Вектор»", "tax_id": "7707083893"},
    "customer": {"name": "ООО «Ромашка»"},
    "currency": "RUB",
    "total_amount": "1200000.00",
    "end_date": "2027-06-30",
}


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    async with client_for(session, REVIEWER) as client:
        yield client


# Raw SQL: review may not import the documents or extraction modules' models.
async def analyzed(session: AsyncSession, decision: str) -> ContractAnalyzed:
    document_id, extraction_id = uuid7(), uuid7()
    await session.execute(
        text(
            "INSERT INTO documents.documents"
            " (id, file_key, file_hash, filename, mime_type, size_bytes, source, status)"
            " VALUES (:id, :key, :hash, 'contract.pdf', 'application/pdf', 1, 'upload',"
            " 'validating')"
        ),
        {"id": document_id, "key": f"k/{document_id}", "hash": document_id.hex},
    )
    await session.execute(
        text(
            "INSERT INTO extraction.extractions"
            " (id, document_id, attempt, page_count, doc_type, data, prompt_version)"
            " VALUES (:id, :document_id, 1, 1, 'contract', CAST(:data AS jsonb), 'test')"
        ),
        {"id": extraction_id, "document_id": document_id, "data": json.dumps(CONTRACT)},
    )
    return ContractAnalyzed(
        document_id=document_id,
        extraction_id=extraction_id,
        analysis_id=uuid7(),
        decision=decision,
    )


async def test_auto_contract_is_approved_as_contract(session: AsyncSession) -> None:
    event = await analyzed(session, "auto")

    await route_contract(session, event)

    row = await session.get(ApprovedDocument, event.document_id)
    assert row is not None
    assert (row.doc_type, row.approved_by, row.counterparty_id) == (
        "contract",
        SYSTEM_APPROVER,
        None,
    )
    [message] = await published(session, DocumentApproved)
    assert message.is_contract
    # Readers of approved invoices never see contracts.
    assert await get_approved_document(session, event.document_id) is None
    assert await approved_documents_between(session, None, None, 10) == []
    approved = await get_approved_contract(session, event.document_id)
    assert approved is not None
    assert approved.contract.supplier.name == "ООО «Вектор»"


async def test_risky_contract_gets_a_task(session: AsyncSession, client: AsyncClient) -> None:
    event = await analyzed(session, "review")

    await route_contract(session, event)
    await route_contract(session, event)  # a repeated delivery is ignored

    [task] = await session.scalars(
        select(ReviewTask).where(ReviewTask.document_id == event.document_id)
    )
    assert (task.contract_analysis_id, task.validation_run_id) == (event.analysis_id, None)
    assert len(await published(session, ReviewRequired)) == 1

    item = (await client.get("/api/reviews")).json()["items"][0]
    assert (item["supplier_name"], item["invoice_number"], item["gross_total"]) == (
        "ООО «Вектор»",
        "17/2026",
        "1200000.00",
    )
    detail = (await client.get(f"/api/reviews/{task.id}")).json()
    assert (detail["doc_type"], detail["extracted"]) == ("contract", None)
    assert detail["extracted_contract"]["number"] == "17/2026"
    assert detail["contract_analysis_id"] == str(event.analysis_id)


async def test_approve_contract_with_corrections(
    session: AsyncSession, client: AsyncClient
) -> None:
    event = await analyzed(session, "review")
    await route_contract(session, event)
    task = await session.scalar(
        select(ReviewTask).where(ReviewTask.document_id == event.document_id)
    )
    assert task is not None
    corrected = {**CONTRACT, "end_date": "2027-12-31", "subject": "  "}

    response = await client.post(f"/api/reviews/{task.id}/approve", json={"contract": corrected})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "approved"
    assert body["approved_contract"]["end_date"] == "2027-12-31"
    assert body["approved_contract"]["subject"] is None
    assert [c["field_path"] for c in body["corrections"]] == ["end_date"]
    corrections = list(await session.scalars(select(FieldCorrection)))
    assert [(c.old_value, c.new_value) for c in corrections] == [("2027-06-30", "2027-12-31")]
    [message] = await published(session, DocumentApproved)
    assert message.doc_type == "contract"


async def test_body_must_match_the_document_type(
    session: AsyncSession, client: AsyncClient
) -> None:
    event = await analyzed(session, "review")
    await route_contract(session, event)
    contract_task = await session.scalar(
        select(ReviewTask).where(ReviewTask.document_id == event.document_id)
    )
    invoice_task = await pending_review(session)
    assert contract_task is not None

    wrong = [
        (contract_task.id, {"invoice": INVOICE}),
        (contract_task.id, {}),
        (invoice_task.id, {"contract": CONTRACT}),
        (invoice_task.id, {"invoice": INVOICE, "contract": CONTRACT}),
    ]
    for task_id, body in wrong:
        response = await client.post(f"/api/reviews/{task_id}/approve", json=body)
        assert response.status_code == 422, body
    assert await published(session, DocumentApproved) == []
