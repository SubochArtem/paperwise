import asyncio
import socket
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager

import httpcore2
import httpx2

from app.shared.network import is_public_ip
from app.shared.webhook import WebhookBlockedError, WebhookError, WebhookRequest, WebhookResponse

TIMEOUT_SECONDS = 15.0
MAX_RESPONSE_BYTES = 64 * 1024


class PublicOnlyBackend(httpcore2.AsyncNetworkBackend):
    """Resolves the host itself and connects to a checked address.

    Connecting to the address that was checked (not resolving again) defeats DNS rebinding;
    TLS still verifies the certificate against the original host name.
    """

    def __init__(self, inner: httpcore2.AsyncNetworkBackend | None = None) -> None:
        self._inner = inner or httpcore2.AnyIOBackend()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,  # noqa: ASYNC109 (httpcore interface)
        local_address: str | None = None,
        socket_options: Iterable[httpcore2.SOCKET_OPTION] | None = None,
    ) -> httpcore2.AsyncNetworkStream:
        async with asyncio.timeout(timeout):
            address = await _resolve_public(host, port)
        return await self._inner.connect_tcp(
            address, port, timeout, local_address=local_address, socket_options=socket_options
        )

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,  # noqa: ASYNC109 (httpcore interface)
        socket_options: Iterable[httpcore2.SOCKET_OPTION] | None = None,
    ) -> httpcore2.AsyncNetworkStream:
        raise WebhookBlockedError("Unix sockets are not allowed")

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


async def _resolve_public(host: str, port: int) -> str:
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as error:
        raise httpcore2.ConnectError(f"Cannot resolve {host}: {error}") from error
    addresses = [str(info[4][0]) for info in infos]
    if not addresses or not all(is_public_ip(address) for address in addresses):
        raise WebhookBlockedError(f"Webhook host {host} resolves to a private or local address")
    return addresses[0]


class HttpWebhookClient:
    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client

    async def post(self, request: WebhookRequest) -> WebhookResponse:
        try:
            async with self._client.stream(
                "POST", request.url, content=request.body, headers=dict(request.headers)
            ) as response:
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) >= MAX_RESPONSE_BYTES:
                        break
        except httpx2.HTTPError as error:
            raise WebhookError(f"{type(error).__name__}: {error}") from error
        return WebhookResponse(
            status_code=response.status_code,
            body=bytes(body[:MAX_RESPONSE_BYTES]).decode(errors="replace"),
        )


def _public_only_transport() -> httpx2.AsyncHTTPTransport:
    # httpx2 does not expose the network backend, so the pool is rebuilt with the guarded one.
    transport = httpx2.AsyncHTTPTransport(trust_env=False)
    transport._pool = httpcore2.AsyncConnectionPool(
        ssl_context=httpx2.create_ssl_context(trust_env=False),
        network_backend=PublicOnlyBackend(),
    )
    return transport


@asynccontextmanager
async def open_webhook_client(*, allow_private: bool = False) -> AsyncIterator[HttpWebhookClient]:
    transport = None if allow_private else _public_only_transport()
    async with httpx2.AsyncClient(
        timeout=TIMEOUT_SECONDS, follow_redirects=False, transport=transport, trust_env=False
    ) as client:
        yield HttpWebhookClient(client)
