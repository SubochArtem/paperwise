from app.shared.llm import LLMError, LLMRequest, LLMResponse, LLMUsage


class FakeLLMProvider:
    def __init__(self, *responses: str | LLMError) -> None:
        self._responses = list(responses)
        self.requests: list[LLMRequest] = []

    async def complete_json(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        response = self._responses.pop(0)
        if isinstance(response, LLMError):
            raise response
        return LLMResponse(
            text=response,
            model="fake-model",
            usage=LLMUsage(input_tokens=100, cached_input_tokens=0, output_tokens=50),
            latency_ms=10,
        )


class InMemoryFileStorage:
    def __init__(self, objects: dict[str, bytes] | None = None) -> None:
        self.objects = objects or {}

    async def get(self, key: str) -> bytes:
        return self.objects[key]
