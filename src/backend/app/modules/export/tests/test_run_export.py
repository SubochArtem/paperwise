import json
from uuid import UUID, uuid7

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.export.domain import JobStatus, sign
from app.modules.export.events import ExportCompleted, ExportFailed, ExportRequested
from app.modules.export.features.queue_exports import queue_exports
from app.modules.export.features.run_export import RetryableResponseError, RunExport
from app.modules.export.models import ExportJob
from app.modules.export.tests.factories import add_approved_document, add_job, add_target
from app.modules.export.tests.fakes import FakeWebhookClient
from app.modules.review.events import DocumentApproved
from app.shared.events import Event
from app.shared.outbox import OutboxMessage
from app.shared.webhook import WebhookError


async def published[E: Event](session: AsyncSession, event_class: type[E]) -> list[E]:
    messages = await session.scalars(
        select(OutboxMessage).where(OutboxMessage.event_type == event_class.event_type)
    )
    return [event_class.model_validate(m.payload) for m in messages]


async def jobs_of(session: AsyncSession, document_id: UUID) -> list[ExportJob]:
    return list(
        await session.scalars(
            select(ExportJob).where(ExportJob.document_id == document_id).order_by(ExportJob.id)
        )
    )


def approved(document_id: UUID) -> DocumentApproved:
    return DocumentApproved(document_id=document_id, extraction_id=uuid7(), approved_by="system")


def requested(job: ExportJob) -> ExportRequested:
    return ExportRequested(job_id=job.id, document_id=job.document_id)


@pytest.fixture
def webhook() -> FakeWebhookClient:
    return FakeWebhookClient()


async def test_queue_creates_a_job_per_enabled_target(session: AsyncSession) -> None:
    first = await add_target(session, name="A")
    second = await add_target(session, name="B")
    await add_target(session, name="Off", enabled=False)
    document_id = uuid7()

    await queue_exports(session, approved(document_id))
    await queue_exports(session, approved(document_id))

    jobs = await jobs_of(session, document_id)
    assert {job.target_id for job in jobs} == {first.id, second.id}
    assert {job.status for job in jobs} == {JobStatus.PENDING}
    messages = await published(session, ExportRequested)
    assert {m.job_id for m in messages} == {job.id for job in jobs}


async def test_queue_without_targets_does_nothing(session: AsyncSession) -> None:
    document_id = uuid7()

    await queue_exports(session, approved(document_id))

    assert await jobs_of(session, document_id) == []
    assert await published(session, ExportRequested) == []


async def test_delivers_signed_payload(session: AsyncSession, webhook: FakeWebhookClient) -> None:
    counterparty_id = uuid7()
    document_id = await add_approved_document(
        session, filename="счёт.pdf", counterparty_id=counterparty_id
    )
    target = await add_target(session, url="https://erp.example.com/in", secret="s3cret")
    job = await add_job(session, document_id, target)
    webhook.respond(200, "thanks")

    await RunExport(webhook)(session, requested(job))

    [request] = webhook.requests
    assert request.url == "https://erp.example.com/in"
    payload = json.loads(request.body)
    assert payload["delivery_id"] == str(job.id)
    assert payload["document"] == {
        "id": str(document_id),
        "filename": "счёт.pdf",
        "source": "upload",
    }
    assert payload["counterparty_id"] == str(counterparty_id)
    assert payload["invoice"]["gross_total"] == "1200.50"
    assert payload["invoice"]["number"] == "INV-7"
    timestamp = int(request.headers["X-Paperwise-Timestamp"])
    assert request.headers["X-Paperwise-Signature"] == sign("s3cret", timestamp, request.body)
    await session.flush()
    assert (job.status, job.attempts, job.response_status, job.response) == (
        JobStatus.SUCCEEDED,
        1,
        200,
        "thanks",
    )
    assert job.completed_at is not None
    [completed] = await published(session, ExportCompleted)
    assert (completed.document_id, completed.target_count) == (document_id, 1)


async def test_completes_document_only_after_all_targets(
    session: AsyncSession, webhook: FakeWebhookClient
) -> None:
    document_id = await add_approved_document(session)
    first = await add_job(session, document_id, await add_target(session, name="A"))
    second = await add_job(session, document_id, await add_target(session, name="B"))
    run = RunExport(webhook)

    await run(session, requested(first))
    assert await published(session, ExportCompleted) == []

    await run(session, requested(second))
    [completed] = await published(session, ExportCompleted)
    assert completed.target_count == 2


async def test_client_error_fails_the_job(
    session: AsyncSession, webhook: FakeWebhookClient
) -> None:
    document_id = await add_approved_document(session)
    job = await add_job(session, document_id, await add_target(session))
    webhook.respond(422, "bad payload")

    await RunExport(webhook)(session, requested(job))

    await session.flush()
    assert (job.status, job.error, job.response_status, job.response, job.attempts) == (
        JobStatus.FAILED,
        "HTTP 422",
        422,
        "bad payload",
        1,
    )
    [failed] = await published(session, ExportFailed)
    assert (failed.job_id, failed.target_id, failed.error) == (job.id, job.target_id, "HTTP 422")
    assert await published(session, ExportCompleted) == []


@pytest.mark.parametrize("status_code", [429, 503])
async def test_server_error_is_retried(
    session: AsyncSession, webhook: FakeWebhookClient, status_code: int
) -> None:
    document_id = await add_approved_document(session)
    job = await add_job(session, document_id, await add_target(session))
    webhook.respond(status_code)

    with pytest.raises(RetryableResponseError):
        await RunExport(webhook)(session, requested(job))


async def test_connection_error_is_retried(
    session: AsyncSession, webhook: FakeWebhookClient
) -> None:
    document_id = await add_approved_document(session)
    job = await add_job(session, document_id, await add_target(session))
    webhook.responses.append(WebhookError("ConnectError: refused"))

    with pytest.raises(WebhookError):
        await RunExport(webhook)(session, requested(job))


async def test_give_up_fails_the_job_with_the_last_response(
    session: AsyncSession, webhook: FakeWebhookClient
) -> None:
    document_id = await add_approved_document(session)
    job = await add_job(session, document_id, await add_target(session))
    webhook.respond(503, "maintenance")
    run = RunExport(webhook)
    with pytest.raises(RetryableResponseError) as error:
        await run(session, requested(job))

    await run.give_up(session, requested(job), error.value)

    await session.flush()
    assert (job.status, job.error, job.response_status, job.response) == (
        JobStatus.FAILED,
        "HTTP 503",
        503,
        "maintenance",
    )
    assert len(await published(session, ExportFailed)) == 1


@pytest.mark.parametrize("status", [JobStatus.SUCCEEDED, JobStatus.FAILED])
async def test_finished_job_is_not_delivered_again(
    session: AsyncSession, webhook: FakeWebhookClient, status: JobStatus
) -> None:
    document_id = await add_approved_document(session)
    job = await add_job(session, document_id, await add_target(session), status=status)
    run = RunExport(webhook)

    await run(session, requested(job))
    await run.give_up(session, requested(job), RuntimeError("late"))

    assert webhook.requests == []
    await session.flush()
    assert job.status == status
    assert await published(session, ExportFailed) == []
