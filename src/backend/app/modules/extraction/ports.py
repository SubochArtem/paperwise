from typing import Protocol

from app.shared.llm import LLMRequest, LLMResponse


class LLMProvider(Protocol):
    async def complete_json(self, request: LLMRequest) -> LLMResponse:
        """Return a JSON object as text; the prompt must ask for JSON. Raises `LLMError`."""
        ...


class FileStorage(Protocol):
    async def get(self, key: str) -> bytes: ...
