from dataclasses import dataclass
from functools import partial

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.events import (
    ExtractionCompleted,
    ExtractionFailed,
    ExtractionStarted,
)
from app.modules.extraction.extractor import extract_file
from app.modules.extraction.features.extraction_settings import supplier_memory_enabled
from app.modules.extraction.models import Extraction
from app.modules.extraction.ports import FileStorage, LLMProvider, SupplierExamples
from app.modules.extraction.prompt import PROMPT_VERSION
from app.shared.config import Settings
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ExtractDocument:
    llm: LLMProvider
    storage: FileStorage
    settings: Settings
    examples: SupplierExamples | None = None

    async def __call__(self, session: AsyncSession, event: ExtractionStarted) -> None:
        extraction = await _new_attempt(session, event)
        await self._extract(session, extraction, event)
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

    async def _extract(
        self, session: AsyncSession, extraction: Extraction, event: ExtractionStarted
    ) -> None:
        data = await self.storage.get(event.file_key)
        find_examples = None
        if self.examples is not None and await supplier_memory_enabled(session, self.settings):
            find_examples = partial(self.examples, session, event.document_id)
        attempt = await extract_file(self.llm, data, event.mime_type, self.settings, find_examples)
        extraction.prompt_version = attempt.prompt_version
        extraction.page_count = attempt.page_count
        extraction.input_mode = attempt.input_mode
        extraction.model = attempt.model
        extraction.raw_response = attempt.raw_response
        if attempt.usage is not None:
            extraction.tokens_in = attempt.usage.input_tokens
            extraction.tokens_cached = attempt.usage.cached_input_tokens
            extraction.tokens_out = attempt.usage.output_tokens
        extraction.latency_ms = attempt.latency_ms
        extraction.cost = attempt.cost
        extraction.doc_type = attempt.doc_type
        document = attempt.contract or attempt.invoice
        extraction.data = document.model_dump(mode="json") if document else None
        extraction.error = attempt.error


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
