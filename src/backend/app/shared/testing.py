from uuid import UUID, uuid7

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def insert_document(
    session: AsyncSession,
    document_id: UUID | None = None,
    *,
    owner_id: UUID | None = None,
    status: str = "extracting",
) -> UUID:
    """Test helper: a bare documents row, with raw SQL because module tests may not import
    the documents module's models. Does nothing if the row exists."""
    document_id = document_id or uuid7()
    await session.execute(
        text(
            "INSERT INTO documents.documents"
            " (id, owner_id, file_key, file_hash, filename, mime_type, size_bytes, source, status)"
            " VALUES (:id, :owner_id, :key, :hash, 'invoice.pdf', 'application/pdf', 1,"
            " 'upload', :status) ON CONFLICT (id) DO NOTHING"
        ),
        {
            "id": document_id,
            "owner_id": owner_id,
            "key": f"documents/{document_id}",
            "hash": document_id.hex,
            "status": status,
        },
    )
    return document_id
