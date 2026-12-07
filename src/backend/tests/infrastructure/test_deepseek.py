import base64
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx2
import pytest
from openai import AsyncOpenAI
from pydantic import SecretStr

from app.infrastructure.deepseek import DeepSeekLLMProvider, open_deepseek_provider
from app.modules.extraction.ports import LLMProvider
from app.modules.extraction.tests.fakes import FakeLLMProvider
from app.shared.config import Settings
from app.shared.llm import ImagePart, LLMError, LLMRequest, TextPart

type Handler = Callable[[httpx2.Request], httpx2.Response]

REQUEST = LLMRequest(
    system="Extract the invoice as JSON.",
    content=[TextPart("Invoice #1"), ImagePart(b"\x89PNG", "image/png")],
    max_output_tokens=1000,
)


def completion(
    content: str | None = '{"number": "1"}', finish_reason: str = "stop"
) -> dict[str, Any]:
    return {
        "id": "cmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "deepseek-flash",
        "choices": [
            {
                "index": 0,
                "finish_reason": finish_reason,
                "message": {"role": "assistant", "content": content},
            }
        ],
        "usage": {
            "prompt_tokens": 120,
            "completion_tokens": 30,
            "total_tokens": 150,
            "prompt_tokens_details": {"cached_tokens": 64},
            "prompt_cache_hit_tokens": 64,
            "prompt_cache_miss_tokens": 56,
        },
    }


@pytest.fixture
async def make_provider() -> AsyncIterator[Callable[[Handler], DeepSeekLLMProvider]]:
    clients: list[AsyncOpenAI] = []

    def make(handler: Handler) -> DeepSeekLLMProvider:
        client = AsyncOpenAI(
            api_key="test-key",
            base_url="https://deepseek.test",
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
        )
        clients.append(client)
        return DeepSeekLLMProvider(client, "deepseek-flash")

    yield make
    for client in clients:
        await client.close()


async def test_sends_json_mode_request_with_text_and_images(
    make_provider: Callable[[Handler], DeepSeekLLMProvider],
) -> None:
    sent: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=completion())

    await make_provider(handler).complete_json(REQUEST)

    body = sent[0]
    assert body["model"] == "deepseek-flash"
    assert body["response_format"] == {"type": "json_object"}
    assert body["thinking"] == {"type": "disabled"}
    assert body["max_tokens"] == 1000
    assert body["temperature"] == 0.0
    assert body["messages"][0] == {"role": "system", "content": "Extract the invoice as JSON."}
    assert body["messages"][1]["content"] == [
        {"type": "text", "text": "Invoice #1"},
        {
            "type": "image_url",
            "image_url": {"url": "data:image/png;base64," + base64.b64encode(b"\x89PNG").decode()},
        },
    ]


async def test_returns_text_usage_and_raw_response(
    make_provider: Callable[[Handler], DeepSeekLLMProvider],
) -> None:
    provider = make_provider(lambda _: httpx2.Response(200, json=completion()))

    response = await provider.complete_json(REQUEST)

    assert response.text == '{"number": "1"}'
    assert response.model == "deepseek-flash"
    assert response.usage.input_tokens == 120
    assert response.usage.cached_input_tokens == 64
    assert response.usage.output_tokens == 30
    assert response.latency_ms >= 0
    assert response.raw["id"] == "cmpl-1"


@pytest.mark.parametrize(
    ("body", "retryable"),
    [
        (completion(content="   "), True),
        (completion(content=None), True),
        (completion(finish_reason="length"), False),
    ],
)
async def test_rejects_unusable_output(
    make_provider: Callable[[Handler], DeepSeekLLMProvider],
    body: dict[str, Any],
    retryable: bool,
) -> None:
    provider = make_provider(lambda _: httpx2.Response(200, json=body))

    with pytest.raises(LLMError) as error:
        await provider.complete_json(REQUEST)

    assert error.value.retryable is retryable


@pytest.mark.parametrize(
    ("status", "retryable"), [(429, True), (500, True), (503, True), (400, False), (401, False)]
)
async def test_maps_api_errors(
    make_provider: Callable[[Handler], DeepSeekLLMProvider], status: int, retryable: bool
) -> None:
    provider = make_provider(lambda _: httpx2.Response(status, json={"error": {"message": "x"}}))

    with pytest.raises(LLMError) as error:
        await provider.complete_json(REQUEST)

    assert error.value.retryable is retryable


async def test_maps_connection_errors(
    make_provider: Callable[[Handler], DeepSeekLLMProvider],
) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    with pytest.raises(LLMError) as error:
        await make_provider(handler).complete_json(REQUEST)

    assert error.value.retryable is True


@pytest.mark.parametrize("api_key", [None, SecretStr("")])
async def test_open_requires_api_key(api_key: SecretStr | None) -> None:
    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
        async with open_deepseek_provider(Settings(app_env="test", deepseek_api_key=api_key)):
            pass


async def test_adapters_satisfy_the_port(
    make_provider: Callable[[Handler], DeepSeekLLMProvider],
) -> None:
    providers: list[LLMProvider] = [
        make_provider(lambda _: httpx2.Response(200)),
        FakeLLMProvider(),
    ]
    assert len(providers) == 2
