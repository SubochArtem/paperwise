from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class WebhookRequest:
    url: str
    body: bytes
    headers: Mapping[str, str]


@dataclass(frozen=True)
class WebhookResponse:
    status_code: int
    body: str


class WebhookError(Exception):
    """The request did not get an HTTP response (connection error, timeout)."""


class WebhookBlockedError(WebhookError):
    """The URL points to a private or local address; retrying will not help."""
