from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import public as documents
from app.modules.export.domain import (
    MAX_ERROR_LENGTH,
    MAX_STORED_RESPONSE_LENGTH,
    DeliveryOutcome,
    JobStatus,
    classify_status,
    encode_payload,
    truncate,
    webhook_headers,
    webhook_payload,
)
from app.modules.export.events import ExportCompleted, ExportFailed, ExportRequested
from app.modules.export.models import ExportJob, ExportTarget
from app.modules.export.ports import WebhookClient
from app.modules.review import public as review
from app.shared.outbox import publish
from app.shared.webhook import WebhookRequest, WebhookResponse

logger = structlog.get_logger(__name__)


class RetryableResponseError(Exception):
    def __init__(self, response: WebhookResponse) -> None:
        super().__init__(f"HTTP {response.status_code}")
        self.response = response


@dataclass(frozen=True)
class RunExport:
    webhook: WebhookClient

    async def __call__(self, session: AsyncSession, event: ExportRequested) -> None:
        jobs = await _lock_document_jobs(session, event.document_id)
        job = jobs.get(event.job_id)
        if job is None or job.status != JobStatus.PENDING:
            logger.info("export_skipped", job_id=str(event.job_id))
            return
        target = await session.get_one(ExportTarget, job.target_id)
        response = await self.webhook.post(await _webhook_request(session, job, target))
        outcome = classify_status(response.status_code)
        if outcome is DeliveryOutcome.RETRY:
            raise RetryableResponseError(response)

        _record_response(job, response)
        if outcome is DeliveryOutcome.FAILED:
            _fail(session, job, f"HTTP {response.status_code}")
            return
        _complete(job, JobStatus.SUCCEEDED)
        logger.info("export_succeeded", job_id=str(job.id), document_id=str(job.document_id))
        if all(other.status == JobStatus.SUCCEEDED for other in jobs.values()):
            publish(session, ExportCompleted(document_id=job.document_id, target_count=len(jobs)))

    async def give_up(
        self, session: AsyncSession, event: ExportRequested, error: Exception
    ) -> None:
        jobs = await _lock_document_jobs(session, event.document_id)
        job = jobs.get(event.job_id)
        if job is None or job.status != JobStatus.PENDING:
            return
        if isinstance(error, RetryableResponseError):
            _record_response(job, error.response)
        _fail(session, job, str(error) or repr(error))


# Locking all jobs of the document serializes their runs, so exactly one run sees the last
# success and publishes ExportCompleted.
async def _lock_document_jobs(session: AsyncSession, document_id: UUID) -> dict[UUID, ExportJob]:
    jobs = await session.scalars(
        select(ExportJob)
        .where(ExportJob.document_id == document_id)
        .order_by(ExportJob.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {job.id: job for job in jobs}


async def _webhook_request(
    session: AsyncSession, job: ExportJob, target: ExportTarget
) -> WebhookRequest:
    approved = await review.get_approved_document(session, job.document_id)
    document = await documents.get_document(session, job.document_id)
    if approved is None or document is None:
        raise LookupError(f"Approved document {job.document_id} not found")
    body = encode_payload(
        webhook_payload(
            delivery_id=job.id,
            document_id=document.id,
            filename=document.filename,
            source=document.source,
            approved_by=approved.approved_by,
            approved_at=approved.approved_at,
            counterparty_id=approved.counterparty_id,
            invoice=approved.invoice.model_dump(mode="json"),
        )
    )
    headers = webhook_headers(
        delivery_id=job.id,
        timestamp=int(datetime.now(UTC).timestamp()),
        body=body,
        secret=target.config.get("secret"),
    )
    return WebhookRequest(url=target.config["url"], body=body, headers=headers)


def _record_response(job: ExportJob, response: WebhookResponse) -> None:
    job.response_status = response.status_code
    job.response = truncate(response.body, MAX_STORED_RESPONSE_LENGTH)


def _complete(job: ExportJob, status: JobStatus, error: str | None = None) -> None:
    job.status = status
    job.error = error
    job.attempts += 1
    job.completed_at = datetime.now(UTC)


def _fail(session: AsyncSession, job: ExportJob, error: str) -> None:
    error = truncate(error, MAX_ERROR_LENGTH)
    _complete(job, JobStatus.FAILED, error)
    logger.warning("export_failed", job_id=str(job.id), error=error)
    publish(
        session,
        ExportFailed(
            document_id=job.document_id, job_id=job.id, target_id=job.target_id, error=error
        ),
    )
