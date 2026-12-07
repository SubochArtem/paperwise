from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.models import Extraction
from app.modules.extraction.schemas import DocType, Invoice, InvoiceLine, Party

__all__ = ["DocType", "ExtractionResult", "Invoice", "InvoiceLine", "Party", "get_extraction"]


@dataclass(frozen=True)
class ExtractionResult:
    id: UUID
    document_id: UUID
    doc_type: DocType | None
    invoice: Invoice | None


async def get_extraction(session: AsyncSession, extraction_id: UUID) -> ExtractionResult | None:
    extraction = await session.get(Extraction, extraction_id)
    if extraction is None:
        return None
    return ExtractionResult(
        id=extraction.id,
        document_id=extraction.document_id,
        doc_type=DocType(extraction.doc_type) if extraction.doc_type else None,
        invoice=Invoice.model_validate(extraction.data) if extraction.data is not None else None,
    )
