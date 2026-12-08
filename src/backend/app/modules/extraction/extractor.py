import asyncio
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from pydantic import ValidationError

from app.modules.extraction.document_content import DocumentContentError, load_document_content
from app.modules.extraction.domain import InputMode, TokenPrices, input_mode, llm_cost
from app.modules.extraction.ports import LLMProvider
from app.modules.extraction.prompt import PROMPT_VERSION, build_request
from app.modules.extraction.schemas import DocType, ExtractionOutput, Invoice
from app.shared.config import Settings
from app.shared.llm import LLMError, LLMUsage


@dataclass
class ExtractionAttempt:
    """One extraction call; fields are filled as far as the call got before `error`."""

    prompt_version: str = PROMPT_VERSION
    page_count: int | None = None
    input_mode: InputMode | None = None
    model: str | None = None
    raw_response: dict[str, Any] | None = None
    usage: LLMUsage | None = None
    latency_ms: int | None = None
    cost: Decimal | None = None
    doc_type: DocType | None = None
    invoice: Invoice | None = None
    error: str | None = None


async def extract_file(
    llm: LLMProvider, data: bytes, mime_type: str, settings: Settings
) -> ExtractionAttempt:
    """Runs the production extraction on a file. Raises only retryable `LLMError`s."""
    attempt = ExtractionAttempt()
    try:
        await _extract(attempt, llm, data, mime_type, settings)
    except (DocumentContentError, ValidationError) as e:
        attempt.error = str(e)
    except LLMError as e:
        if e.retryable:
            raise
        attempt.error = str(e)
    return attempt


async def _extract(
    attempt: ExtractionAttempt, llm: LLMProvider, data: bytes, mime_type: str, settings: Settings
) -> None:
    content = await asyncio.to_thread(
        load_document_content,
        data,
        mime_type,
        max_pages=settings.extraction_max_pages,
        dpi=settings.extraction_render_dpi,
        max_side_px=settings.extraction_max_image_side_px,
    )
    attempt.page_count = content.page_count
    attempt.input_mode = input_mode(content.page_modes)

    response = await llm.complete_json(build_request(content.parts))
    attempt.model = response.model
    attempt.raw_response = response.raw or {"text": response.text}
    attempt.usage = response.usage
    attempt.latency_ms = response.latency_ms
    prices = token_prices(settings)
    if prices is not None:
        attempt.cost = llm_cost(response.usage, prices)

    output = ExtractionOutput.model_validate_json(response.text)
    attempt.doc_type = output.doc_type
    attempt.invoice = output.invoice


def token_prices(settings: Settings) -> TokenPrices | None:
    prices = (
        settings.llm_price_input_per_mtok,
        settings.llm_price_cached_input_per_mtok,
        settings.llm_price_output_per_mtok,
    )
    if prices[0] is None or prices[1] is None or prices[2] is None:
        return None
    return TokenPrices(input=prices[0], cached_input=prices[1], output=prices[2])
