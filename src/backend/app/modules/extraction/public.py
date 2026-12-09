from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.domain import (
    SUPPLIER_MEMORY_EXAMPLE_COUNT,
    SUPPLIER_MEMORY_MIN_APPROVED,
)
from app.modules.extraction.extractor import ExtractionAttempt, FindExamples, extract_file
from app.modules.extraction.models import Extraction
from app.modules.extraction.ports import LLMProvider
from app.modules.extraction.prompt import PROMPT_VERSION
from app.modules.extraction.schemas import FINANCIAL_TYPES, DocType, Invoice, InvoiceLine, Party

__all__ = [
    "FINANCIAL_TYPES",
    "PROMPT_VERSION",
    "SUPPLIER_MEMORY_EXAMPLE_COUNT",
    "SUPPLIER_MEMORY_MIN_APPROVED",
    "DocType",
    "ExtractionAttempt",
    "ExtractionResult",
    "ExtractionUsage",
    "FindExamples",
    "Invoice",
    "InvoiceLine",
    "LLMProvider",
    "Party",
    "extract_file",
    "get_extraction",
    "get_extractions",
    "get_usage",
]


@dataclass(frozen=True)
class ExtractionResult:
    id: UUID
    document_id: UUID
    doc_type: DocType | None
    invoice: Invoice | None


@dataclass(frozen=True)
class ExtractionUsage:
    attempts: int
    latency_ms: int
    # None when no attempt has a price (LLM prices not configured).
    cost: Decimal | None


async def get_usage(session: AsyncSession, document_id: UUID) -> ExtractionUsage:
    """LLM spend of all attempts of the document, failed ones included."""
    row = (
        await session.execute(
            select(
                func.count(Extraction.id),
                func.coalesce(func.sum(Extraction.latency_ms), 0),
                func.sum(Extraction.cost),
            ).where(Extraction.document_id == document_id)
        )
    ).one()
    return ExtractionUsage(attempts=row[0], latency_ms=int(row[1]), cost=row[2])


async def get_extraction(session: AsyncSession, extraction_id: UUID) -> ExtractionResult | None:
    extraction = await session.get(Extraction, extraction_id)
    return _result(extraction) if extraction is not None else None


async def get_extractions(
    session: AsyncSession, ids: Collection[UUID]
) -> dict[UUID, ExtractionResult]:
    if not ids:
        return {}
    extractions = await session.scalars(select(Extraction).where(Extraction.id.in_(ids)))
    return {extraction.id: _result(extraction) for extraction in extractions}


def _result(extraction: Extraction) -> ExtractionResult:
    return ExtractionResult(
        id=extraction.id,
        document_id=extraction.document_id,
        doc_type=DocType(extraction.doc_type) if extraction.doc_type else None,
        invoice=Invoice.model_validate(extraction.data) if extraction.data is not None else None,
    )
