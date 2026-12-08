import hashlib
import hmac
import json
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

MAX_STORED_RESPONSE_LENGTH = 2000
MAX_ERROR_LENGTH = 1000
SUCCESS_STATUS = range(200, 300)
RETRYABLE_STATUS = frozenset({408, 425, 429})
FIRST_SERVER_ERROR = 500
WEBHOOK_EVENT = "document.approved"
USER_AGENT = "Paperwise-Webhook/1"


class TargetKind(StrEnum):
    WEBHOOK = "webhook"
    GOOGLE_SHEETS = "google_sheets"


class JobStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class DeliveryOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    RETRY = "retry"
    FAILED = "failed"


def classify_status(status_code: int) -> DeliveryOutcome:
    if status_code in SUCCESS_STATUS:
        return DeliveryOutcome.SUCCEEDED
    if status_code in RETRYABLE_STATUS or status_code >= FIRST_SERVER_ERROR:
        return DeliveryOutcome.RETRY
    return DeliveryOutcome.FAILED


def webhook_payload(
    *,
    delivery_id: UUID,
    document_id: UUID,
    filename: str,
    source: str,
    approved_by: str,
    approved_at: datetime,
    counterparty_id: UUID | None,
    invoice: dict[str, Any],
) -> dict[str, Any]:
    return {
        "event": WEBHOOK_EVENT,
        "delivery_id": str(delivery_id),
        "document": {"id": str(document_id), "filename": filename, "source": source},
        "approved_by": approved_by,
        "approved_at": approved_at.isoformat(),
        "counterparty_id": str(counterparty_id) if counterparty_id else None,
        "invoice": invoice,
    }


def encode_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()


def sign(secret: str, timestamp: int, body: bytes) -> str:
    """HMAC-SHA256 over `<timestamp>.<body>`; the timestamp lets receivers reject replays."""
    message = str(timestamp).encode() + b"." + body
    return "sha256=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def webhook_headers(
    *, delivery_id: UUID, timestamp: int, body: bytes, secret: str | None
) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "X-Paperwise-Event": WEBHOOK_EVENT,
        # Stays the same across retries so receivers can drop repeated deliveries.
        "X-Paperwise-Delivery": str(delivery_id),
        "X-Paperwise-Timestamp": str(timestamp),
    }
    if secret:
        headers["X-Paperwise-Signature"] = sign(secret, timestamp, body)
    return headers


def truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"
