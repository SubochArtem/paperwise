from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TextPart:
    text: str


@dataclass(frozen=True)
class ImagePart:
    data: bytes
    mime_type: str


type ContentPart = TextPart | ImagePart


@dataclass(frozen=True)
class LLMRequest:
    system: str
    content: Sequence[ContentPart]
    max_output_tokens: int = 8192
    temperature: float = 0.0


@dataclass(frozen=True)
class LLMUsage:
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str
    usage: LLMUsage
    latency_ms: int
    raw: dict[str, Any] = field(default_factory=dict)


class LLMError(Exception):
    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable
