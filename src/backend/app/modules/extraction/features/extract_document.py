import asyncio
from dataclasses import dataclass

import structlog
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.document_content import DocumentContentError, load_document_content
from app.modules.extraction.domain import input_mode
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
        log = logger.bind(document_id=str(event.document_id))
        extraction = Extraction(
            document_id=event.document_id,
            attempt=await _next_attempt(session, event),
            prompt_version=PROMPT_VERSION,
        )
        session.add(extraction)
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
            log.warning(
                "extraction_failed", extraction_id=str(extraction.id), error=extraction.error
            )
            publish(
                session,
                ExtractionFailed(
                    document_id=event.document_id,
                    extraction_id=extraction.id,
                    reason=extraction.error,
                ),
            )
            return
        assert extraction.doc_type is not None
        assert extraction.page_count is not None
        log.info(
            "extraction_completed", extraction_id=str(extraction.id), doc_type=extraction.doc_type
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

        output = ExtractionOutput.model_validate_json(response.text)
        extraction.doc_type = output.doc_type
        extraction.data = output.invoice.model_dump(mode="json") if output.invoice else None


async def _next_attempt(session: AsyncSession, event: ExtractionStarted) -> int:
    attempts = await session.scalar(
        select(func.count()).where(Extraction.document_id == event.document_id)
    )
    return (attempts or 0) + 1
