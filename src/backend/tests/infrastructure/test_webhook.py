from collections.abc import Callable

import httpx2
import pytest

from app.infrastructure.webhook import MAX_RESPONSE_BYTES, HttpWebhookClient
from app.modules.export.ports import WebhookClient
from app.modules.export.tests.fakes import FakeWebhookClient
from app.shared.webhook import WebhookError, WebhookRequest

REQUEST = WebhookRequest(
    url="https://hooks.example.com/paperwise",
    body=b'{"event":"document.approved"}',
    headers={"Content-Type": "application/json", "X-Paperwise-Delivery": "d-1"},
)


def client(handler: Callable[[httpx2.Request], httpx2.Response]) -> HttpWebhookClient:
    return HttpWebhookClient(httpx2.AsyncClient(transport=httpx2.MockTransport(handler)))


async def test_posts_body_and_headers() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(202, text="accepted")

    response = await client(handler).post(REQUEST)

    assert (response.status_code, response.body) == (202, "accepted")
    [request] = seen
    assert request.method == "POST"
    assert str(request.url) == REQUEST.url
    assert request.content == REQUEST.body
    assert request.headers["X-Paperwise-Delivery"] == "d-1"


async def test_does_not_follow_redirects() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(302, headers={"Location": "https://elsewhere.example.com/"})

    response = await client(handler).post(REQUEST)

    assert response.status_code == 302


async def test_limits_response_body() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(500, content=b"x" * (MAX_RESPONSE_BYTES * 3))

    response = await client(handler).post(REQUEST)

    assert len(response.body) == MAX_RESPONSE_BYTES


async def test_connection_error_becomes_webhook_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    with pytest.raises(WebhookError, match="ConnectError"):
        await client(handler).post(REQUEST)


def test_implementations_satisfy_port() -> None:
    clients: list[WebhookClient] = [client(lambda r: httpx2.Response(200)), FakeWebhookClient()]
    assert len(clients) == 2
