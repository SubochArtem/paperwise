from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.extraction.schemas import Invoice, Party
from app.shared.llm import LLMRequest, LLMResponse


class LLMProvider(Protocol):
    async def complete_json(self, request: LLMRequest) -> LLMResponse:
        """Return a JSON object as text; the prompt must ask for JSON. Raises `LLMError`."""
        ...


class FileStorage(Protocol):
    async def get(self, key: str) -> bytes: ...


class SupplierExamples(Protocol):
    async def __call__(
        self, session: AsyncSession, document_id: UUID, supplier: Party
    ) -> Sequence[Invoice]:
        """Approved invoices of the same supplier from the registry of the document's owner,
        newest first; empty when none or unknown."""
        ...
