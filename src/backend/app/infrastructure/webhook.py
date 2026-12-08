from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2

from app.shared.webhook import WebhookError, WebhookRequest, WebhookResponse

TIMEOUT_SECONDS = 15.0
MAX_RESPONSE_BYTES = 64 * 1024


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


@asynccontextmanager
async def open_webhook_client() -> AsyncIterator[HttpWebhookClient]:
    async with httpx2.AsyncClient(timeout=TIMEOUT_SECONDS, follow_redirects=False) as client:
        yield HttpWebhookClient(client)
