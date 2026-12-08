import hashlib
import hmac
import json
from datetime import UTC, datetime
from uuid import uuid7

import pytest

from app.modules.export.domain import (
    DeliveryOutcome,
    classify_status,
    encode_payload,
    sign,
    truncate,
    webhook_headers,
    webhook_payload,
)


@pytest.mark.parametrize(
    ("status_code", "outcome"),
    [
        (200, DeliveryOutcome.SUCCEEDED),
        (204, DeliveryOutcome.SUCCEEDED),
        (301, DeliveryOutcome.FAILED),
        (400, DeliveryOutcome.FAILED),
        (404, DeliveryOutcome.FAILED),
        (408, DeliveryOutcome.RETRY),
        (429, DeliveryOutcome.RETRY),
        (500, DeliveryOutcome.RETRY),
        (503, DeliveryOutcome.RETRY),
    ],
)
def test_classify_status(status_code: int, outcome: DeliveryOutcome) -> None:
    assert classify_status(status_code) is outcome


def test_payload_is_compact_utf8_json() -> None:
    delivery_id, document_id = uuid7(), uuid7()
    payload = webhook_payload(
        delivery_id=delivery_id,
        document_id=document_id,
        filename="счёт.pdf",
        source="upload",
        approved_by="system",
        approved_at=datetime(2026, 12, 8, 10, 0, tzinfo=UTC),
        counterparty_id=None,
        invoice={"number": "42", "gross_total": "120.00"},
    )

    body = encode_payload(payload)

    assert "счёт.pdf".encode() in body
    assert json.loads(body) == {
        "event": "document.approved",
        "delivery_id": str(delivery_id),
        "document": {"id": str(document_id), "filename": "счёт.pdf", "source": "upload"},
        "approved_by": "system",
        "approved_at": "2026-12-08T10:00:00+00:00",
        "counterparty_id": None,
        "invoice": {"number": "42", "gross_total": "120.00"},
    }


def test_signature_covers_timestamp_and_body() -> None:
    expected = hmac.new(b"secret", b"1700000000.{}", hashlib.sha256).hexdigest()

    assert sign("secret", 1_700_000_000, b"{}") == f"sha256={expected}"
    assert sign("secret", 1_700_000_001, b"{}") != sign("secret", 1_700_000_000, b"{}")


def test_headers_are_signed_only_with_a_secret() -> None:
    delivery_id = uuid7()

    unsigned = webhook_headers(delivery_id=delivery_id, timestamp=1, body=b"{}", secret=None)
    signed = webhook_headers(delivery_id=delivery_id, timestamp=1, body=b"{}", secret="s")

    assert unsigned["X-Paperwise-Delivery"] == str(delivery_id)
    assert "X-Paperwise-Signature" not in unsigned
    assert signed["X-Paperwise-Signature"] == sign("s", 1, b"{}")


def test_truncate() -> None:
    assert truncate("abc", 3) == "abc"
    assert truncate("abcd", 3) == "ab…"
