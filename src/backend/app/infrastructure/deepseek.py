import base64
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import openai
from openai import AsyncOpenAI

from app.shared.config import Settings
from app.shared.llm import ContentPart, ImagePart, LLMError, LLMRequest, LLMResponse, LLMUsage

RETRYABLE_STATUS = frozenset({408, 409, 429})
FIRST_SERVER_ERROR = 500


class DeepSeekLLMProvider:
    def __init__(self, client: AsyncOpenAI, model: str, *, thinking: bool = False) -> None:
        self._client = client
        self._model = model
        self._thinking = thinking

    async def complete_json(self, request: LLMRequest) -> LLMResponse:
        started = time.perf_counter()
        try:
            completion = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": [_content_part(p) for p in request.content]},
                ],
                response_format={"type": "json_object"},
                max_tokens=request.max_output_tokens,
                temperature=request.temperature,
                extra_body={"thinking": {"type": "enabled" if self._thinking else "disabled"}},
            )
        except openai.APIStatusError as error:
            retryable = (
                error.status_code in RETRYABLE_STATUS or error.status_code >= FIRST_SERVER_ERROR
            )
            raise LLMError(
                f"DeepSeek API error {error.status_code}", retryable=retryable
            ) from error
        except openai.APIConnectionError as error:
            raise LLMError("DeepSeek API unreachable", retryable=True) from error
        latency_ms = round((time.perf_counter() - started) * 1000)

        if not completion.choices:
            raise LLMError("DeepSeek returned no choices", retryable=True)
        choice = completion.choices[0]
        if choice.finish_reason == "length":
            raise LLMError("DeepSeek output truncated by max tokens", retryable=False)
        text = choice.message.content or ""
        # JSON mode replaces non-JSON output with spaces instead of failing.
        if not text.strip():
            raise LLMError("DeepSeek returned blank JSON output", retryable=True)

        usage = completion.usage
        return LLMResponse(
            text=text,
            model=completion.model,
            usage=LLMUsage(
                input_tokens=usage.prompt_tokens if usage else 0,
                cached_input_tokens=_cached_tokens(usage),
                output_tokens=usage.completion_tokens if usage else 0,
            ),
            latency_ms=latency_ms,
            raw=completion.model_dump(mode="json"),
        )


def _content_part(part: ContentPart) -> Any:
    if isinstance(part, ImagePart):
        encoded = base64.b64encode(part.data).decode("ascii")
        return {
            "type": "image_url",
            "image_url": {"url": f"data:{part.mime_type};base64,{encoded}"},
        }
    return {"type": "text", "text": part.text}


def _cached_tokens(usage: openai.types.CompletionUsage | None) -> int:
    if usage is None or usage.prompt_tokens_details is None:
        return 0
    return usage.prompt_tokens_details.cached_tokens or 0


@asynccontextmanager
async def open_deepseek_provider(settings: Settings) -> AsyncIterator[DeepSeekLLMProvider]:
    if settings.deepseek_api_key is None or not settings.deepseek_api_key.get_secret_value():
        raise RuntimeError("DEEPSEEK_API_KEY is not set")
    async with AsyncOpenAI(
        api_key=settings.deepseek_api_key.get_secret_value(),
        base_url=settings.deepseek_base_url,
        timeout=settings.llm_timeout_seconds,
    ) as client:
        yield DeepSeekLLMProvider(client, settings.llm_model, thinking=settings.llm_thinking)
