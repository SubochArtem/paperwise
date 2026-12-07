import asyncio
from dataclasses import dataclass

import structlog
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.document_content import DocumentContentError, load_document_content
from app.modules.extraction.domain import TokenPrices, input_mode, llm_cost
from app.modules.extraction.events import (
    ExtractionCompleted,
    ExtractionFailed,
    ExtractionStarted,
)
from app.modules.extraction.models import Extraction
from app.modules.extraction.ports import FileStorage, LLMProvider
from app.modules.extraction.prompt import PROMPT_VERSION, build_request
from app.modules.extraction.schemas import ExtractionOutput
from app.shared.config import Settings
from app.shared.llm import LLMError
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ExtractDocument:
    llm: LLMProvider
    storage: FileStorage
    settings: Settings

    async def __call__(self, session: AsyncSession, event: ExtractionStarted) -> None:
        extraction = await _new_attempt(session, event)
        try:
            await self._extract(extraction, event)
        except (DocumentContentError, ValidationError) as e:
            extraction.error = str(e)
        except LLMError as e:
            if e.retryable:
                raise
            extraction.error = str(e)
        await session.flush()

        if extraction.error is not None:
            _publish_failure(session, extraction)
            return
        assert extraction.doc_type is not None
        assert extraction.page_count is not None
        logger.info(
            "extraction_completed",
            document_id=str(extraction.document_id),
            extraction_id=str(extraction.id),
            doc_type=extraction.doc_type,
        )
        publish(
            session,
            ExtractionCompleted(
                document_id=event.document_id,
                extraction_id=extraction.id,
                doc_type=extraction.doc_type,
                page_count=extraction.page_count,
            ),
        )

    async def give_up(
        self, session: AsyncSession, event: ExtractionStarted, error: Exception
    ) -> None:
        extraction = await _new_attempt(session, event)
        extraction.error = f"Gave up after repeated errors: {error}"
        await session.flush()
        _publish_failure(session, extraction)

    async def _extract(self, extraction: Extraction, event: ExtractionStarted) -> None:
        data = await self.storage.get(event.file_key)
        content = await asyncio.to_thread(
            load_document_content,
            data,
            event.mime_type,
            max_pages=self.settings.extraction_max_pages,
            dpi=self.settings.extraction_render_dpi,
            max_side_px=self.settings.extraction_max_image_side_px,
        )
        extraction.page_count = content.page_count
        extraction.input_mode = input_mode(content.page_modes)

        response = await self.llm.complete_json(build_request(content.parts))
        extraction.model = response.model
        extraction.raw_response = response.raw or {"text": response.text}
        extraction.tokens_in = response.usage.input_tokens
        extraction.tokens_cached = response.usage.cached_input_tokens
        extraction.tokens_out = response.usage.output_tokens
        extraction.latency_ms = response.latency_ms
        prices = _token_prices(self.settings)
        if prices is not None:
            extraction.cost = llm_cost(response.usage, prices)

        output = ExtractionOutput.model_validate_json(response.text)
        extraction.doc_type = output.doc_type
        extraction.data = output.invoice.model_dump(mode="json") if output.invoice else None


async def _new_attempt(session: AsyncSession, event: ExtractionStarted) -> Extraction:
    attempts = await session.scalar(
        select(func.count()).where(Extraction.document_id == event.document_id)
    )
    extraction = Extraction(
        document_id=event.document_id,
        attempt=(attempts or 0) + 1,
        prompt_version=PROMPT_VERSION,
    )
    session.add(extraction)
    return extraction


def _publish_failure(session: AsyncSession, extraction: Extraction) -> None:
    assert extraction.error is not None
    logger.warning(
        "extraction_failed",
        document_id=str(extraction.document_id),
        extraction_id=str(extraction.id),
        error=extraction.error,
    )
    publish(
        session,
        ExtractionFailed(
            document_id=extraction.document_id,
            extraction_id=extraction.id,
            reason=extraction.error,
        ),
    )


def _token_prices(settings: Settings) -> TokenPrices | None:
    prices = (
        settings.llm_price_input_per_mtok,
        settings.llm_price_cached_input_per_mtok,
        settings.llm_price_output_per_mtok,
    )
    if prices[0] is None or prices[1] is None or prices[2] is None:
        return None
    return TokenPrices(input=prices[0], cached_input=prices[1], output=prices[2])
