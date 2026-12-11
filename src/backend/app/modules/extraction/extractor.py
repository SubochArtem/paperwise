import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from pydantic import ValidationError

from app.modules.extraction.document_content import DocumentContentError, load_document_content
from app.modules.extraction.domain import InputMode, TokenPrices, input_mode, llm_cost
from app.modules.extraction.ports import LLMProvider
from app.modules.extraction.prompt import (
    CONTRACT_PROMPT_VERSION,
    PROMPT_VERSION,
    SUPPLIER_MEMORY_SUFFIX,
    build_contract_request,
    build_request,
)
from app.modules.extraction.schemas import Contract, DocType, ExtractionOutput, Invoice, Party
from app.shared.config import Settings
from app.shared.llm import LLMError, LLMRequest, LLMResponse, LLMUsage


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
    contract: Contract | None = None
    error: str | None = None


type FindExamples = Callable[[Party], Awaitable[Sequence[Invoice]]]


async def extract_file(
    llm: LLMProvider,
    data: bytes,
    mime_type: str,
    settings: Settings,
    find_examples: FindExamples | None = None,
) -> ExtractionAttempt:
    """Runs the production extraction on a file. Raises only retryable `LLMError`s.

    With `find_examples`, a known supplier triggers a second call that shows its approved
    invoices to the model; the second answer replaces the first one. A contract always gets a
    second call with the contract prompt.
    """
    attempt = ExtractionAttempt()
    try:
        await _extract(attempt, llm, data, mime_type, settings, find_examples=find_examples)
    except (DocumentContentError, ValidationError) as e:
        attempt.error = str(e)
    except LLMError as e:
        if e.retryable:
            raise
        attempt.error = str(e)
    return attempt


async def _extract(
    attempt: ExtractionAttempt,
    llm: LLMProvider,
    data: bytes,
    mime_type: str,
    settings: Settings,
    *,
    find_examples: FindExamples | None,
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

    output = await _call(attempt, llm, build_request(content.parts), settings)
    attempt.doc_type = output.doc_type
    if output.doc_type is DocType.CONTRACT:
        attempt.prompt_version = f"{PROMPT_VERSION}+{CONTRACT_PROMPT_VERSION}"
        response = await _complete(attempt, llm, build_contract_request(content.parts), settings)
        attempt.contract = Contract.model_validate_json(response.text)
        return
    if find_examples is not None and output.invoice is not None:
        examples = await find_examples(output.invoice.supplier)
        if examples:
            attempt.prompt_version = PROMPT_VERSION + SUPPLIER_MEMORY_SUFFIX
            output = await _call(attempt, llm, build_request(content.parts, examples), settings)
    attempt.invoice = output.invoice


async def _call(
    attempt: ExtractionAttempt, llm: LLMProvider, request: LLMRequest, settings: Settings
) -> ExtractionOutput:
    response = await _complete(attempt, llm, request, settings)
    output = ExtractionOutput.model_validate_json(response.text)
    if output.doc_type is DocType.CONTRACT:
        return ExtractionOutput(doc_type=output.doc_type)
    return output


async def _complete(
    attempt: ExtractionAttempt, llm: LLMProvider, request: LLMRequest, settings: Settings
) -> LLMResponse:
    response = await llm.complete_json(request)
    _record(attempt, response, settings)
    return response


def _record(attempt: ExtractionAttempt, response: LLMResponse, settings: Settings) -> None:
    """Usage, latency and cost add up over calls; the raw response is the latest one."""
    attempt.model = response.model
    attempt.raw_response = response.raw or {"text": response.text}
    attempt.usage = _sum_usage(attempt.usage, response.usage)
    attempt.latency_ms = (attempt.latency_ms or 0) + response.latency_ms
    prices = token_prices(settings)
    if prices is not None:
        attempt.cost = (attempt.cost or Decimal(0)) + llm_cost(response.usage, prices)


def _sum_usage(total: LLMUsage | None, usage: LLMUsage) -> LLMUsage:
    if total is None:
        return usage
    return LLMUsage(
        input_tokens=total.input_tokens + usage.input_tokens,
        cached_input_tokens=total.cached_input_tokens + usage.cached_input_tokens,
        output_tokens=total.output_tokens + usage.output_tokens,
    )


def token_prices(settings: Settings) -> TokenPrices | None:
    prices = (
        settings.llm_price_input_per_mtok,
        settings.llm_price_cached_input_per_mtok,
        settings.llm_price_output_per_mtok,
    )
    if prices[0] is None or prices[1] is None or prices[2] is None:
        return None
    return TokenPrices(input=prices[0], cached_input=prices[1], output=prices[2])
