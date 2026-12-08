from app.shared.webhook import WebhookError, WebhookRequest, WebhookResponse


class FakeWebhookClient:
    def __init__(self) -> None:
        self.requests: list[WebhookRequest] = []
        self.responses: list[WebhookResponse | WebhookError] = []

    def respond(self, status_code: int, body: str = "") -> None:
        self.responses.append(WebhookResponse(status_code=status_code, body=body))

    async def post(self, request: WebhookRequest) -> WebhookResponse:
        self.requests.append(request)
        response = self.responses.pop(0) if self.responses else WebhookResponse(200, "ok")
        if isinstance(response, WebhookError):
            raise response
        return response
