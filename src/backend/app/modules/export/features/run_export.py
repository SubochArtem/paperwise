from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.counterparties import public as counterparties
from app.modules.documents import public as documents
from app.modules.export.domain import (
    MAX_ERROR_LENGTH,
    MAX_STORED_RESPONSE_LENGTH,
    DeliveryOutcome,
    JobStatus,
    TargetKind,
    classify_status,
    encode_payload,
    truncate,
    webhook_headers,
    webhook_payload,
)
from app.modules.export.events import ExportCompleted, ExportFailed, ExportRequested
from app.modules.export.models import ExportJob, ExportTarget
from app.modules.export.ports import SheetsClient, WebhookClient
from app.modules.export.sheets import SheetsConfig, append_document
from app.modules.export.tables import ApprovedRecord
from app.modules.review import public as review
from app.shared.crypto import get_cipher
from app.shared.google_sheets import SheetsApiError
from app.shared.outbox import publish
from app.shared.webhook import WebhookBlockedError, WebhookRequest, WebhookResponse

logger = structlog.get_logger(__name__)

SHEETS_NOT_CONFIGURED = "Google Sheets is not configured: set GOOGLE_SERVICE_ACCOUNT_FILE"
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_OK = 200


class RetryableResponseError(Exception):
    def __init__(self, response: WebhookResponse) -> None:
        super().__init__(f"HTTP {response.status_code}")
        self.response = response


@dataclass(frozen=True)
class Delivery:
    response_status: int | None
    response: str
    # Set when the delivery failed for good.
    error: str | None = None


@dataclass(frozen=True)
class RunExport:
    webhook: WebhookClient
    sheets: SheetsClient | None = None

    async def __call__(self, session: AsyncSession, event: ExportRequested) -> None:
        jobs = await _lock_document_jobs(session, event.document_id)
        job = jobs.get(event.job_id)
        if job is None or job.status != JobStatus.PENDING:
            logger.info("export_skipped", job_id=str(event.job_id))
            return
        target = await session.get_one(ExportTarget, job.target_id)
        if target.kind == TargetKind.GOOGLE_SHEETS:
            delivery = await self._deliver_to_sheets(session, job, target)
        else:
            delivery = await self._deliver_webhook(session, job, target)

        job.response_status = delivery.response_status
        job.response = truncate(delivery.response, MAX_STORED_RESPONSE_LENGTH)
        if delivery.error is not None:
            _fail(session, job, delivery.error)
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
        elif isinstance(error, SheetsApiError):
            job.response_status = error.status_code
        _fail(session, job, str(error) or repr(error))

    async def _deliver_webhook(
        self, session: AsyncSession, job: ExportJob, target: ExportTarget
    ) -> Delivery:
        try:
            response = await self.webhook.post(await _webhook_request(session, job, target))
        except WebhookBlockedError as blocked:
            return Delivery(None, "", str(blocked))
        outcome = classify_status(response.status_code)
        if outcome is DeliveryOutcome.RETRY:
            raise RetryableResponseError(response)
        error = f"HTTP {response.status_code}" if outcome is DeliveryOutcome.FAILED else None
        return Delivery(response.status_code, response.body, error)

    async def _deliver_to_sheets(
        self, session: AsyncSession, job: ExportJob, target: ExportTarget
    ) -> Delivery:
        if self.sheets is None:
            return Delivery(None, "", SHEETS_NOT_CONFIGURED)
        record = await _approved_record(session, job.document_id)
        await _lock_target(session, target.id)
        try:
            summary = await append_document(
                self.sheets, SheetsConfig.from_stored(target.config), record
            )
        except SheetsApiError as error:
            if error.retryable:
                raise
            message = str(error)
            if error.status_code in (HTTP_FORBIDDEN, HTTP_NOT_FOUND):
                email = self.sheets.service_account_email
                message += f". Share the spreadsheet with {email} as Editor"
            return Delivery(error.status_code, error.message, message)
        return Delivery(HTTP_OK, summary)


# Serializes deliveries to one spreadsheet target, so concurrent documents do not both create
# the sheet or the header row.
async def _lock_target(session: AsyncSession, target_id: UUID) -> None:
    key = func.hashtextextended(f"export-target:{target_id}", 0)
    await session.execute(select(func.pg_advisory_xact_lock(key)))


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
    secret = target.config.get("secret")
    headers = webhook_headers(
        delivery_id=job.id,
        timestamp=int(datetime.now(UTC).timestamp()),
        body=body,
        secret=get_cipher().decrypt(secret) if secret else None,
    )
    return WebhookRequest(url=target.config["url"], body=body, headers=headers)


async def _approved_record(session: AsyncSession, document_id: UUID) -> ApprovedRecord:
    approved = await review.get_approved_document(session, document_id)
    document = await documents.get_document(session, document_id)
    if approved is None or document is None:
        raise LookupError(f"Approved document {document_id} not found")
    counterparty_id = approved.counterparty_id
    names = await counterparties.get_names(session, {counterparty_id} if counterparty_id else set())
    return ApprovedRecord(
        document_id=document_id,
        filename=document.filename,
        approved_at=approved.approved_at,
        auto_approved=approved.auto_approved,
        counterparty=names.get(counterparty_id) if counterparty_id else None,
        invoice=approved.invoice,
    )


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
