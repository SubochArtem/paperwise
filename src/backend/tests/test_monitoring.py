from collections.abc import Iterator
from typing import Any

import pytest
import sentry_sdk
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from app.shared.config import Settings
from app.shared.monitoring import init_error_tracking, report_errors


class CapturingTransport(Transport):
    def __init__(self, options: dict[str, Any] | None = None) -> None:
        super().__init__(options)
        self.events: list[dict[str, Any]] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        event = envelope.get_event()
        if event is not None:
            self.events.append(dict(event))


@pytest.fixture
def transport() -> Iterator[CapturingTransport]:
    capturing = CapturingTransport()
    sentry_sdk.init(dsn="http://public@glitchtip.example.com/1", transport=capturing)
    yield capturing
    sentry_sdk.get_client().close()
    sentry_sdk.get_global_scope().set_client(None)


def test_disabled_without_dsn() -> None:
    init_error_tracking(Settings(app_env="test", sentry_dsn=None), "api")

    assert not sentry_sdk.is_initialized()


def test_error_log_with_exception_is_reported(transport: CapturingTransport) -> None:
    try:
        raise RuntimeError("consumer crashed")
    except RuntimeError as error:
        report_errors(
            None,
            "exception",
            {"event": "gave_up", "exc_info": error, "job": 3, "api_token": "t0k", "level": "error"},
        )
    sentry_sdk.flush()

    [event] = transport.events
    assert event["exception"]["values"][0]["value"] == "consumer crashed"
    assert event["contexts"]["log"] == {"job": "3", "api_token": "[Filtered]"}


def test_error_log_without_exception_becomes_message(transport: CapturingTransport) -> None:
    report_errors(None, "error", {"event": "mailbox_poll_crashed"})
    sentry_sdk.flush()

    [event] = transport.events
    assert event["message"] == "mailbox_poll_crashed"


def test_warnings_are_not_reported(transport: CapturingTransport) -> None:
    report_errors(None, "warning", {"event": "retrying"})
    sentry_sdk.flush()

    assert transport.events == []
