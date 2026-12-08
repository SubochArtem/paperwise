from typing import Protocol

from app.shared.webhook import WebhookRequest, WebhookResponse


class WebhookClient(Protocol):
    async def post(self, request: WebhookRequest) -> WebhookResponse:
        """Sends the request once, without following redirects. Raises `WebhookError`."""
        ...
