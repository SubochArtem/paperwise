from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.modules.documents.dependencies import FileStorageDep
from app.modules.documents.models import Document
from app.shared.db import SessionDep

router = APIRouter(tags=["documents"])


@router.get(
    "/documents/{document_id:uuid}/file",
    response_class=Response,
    responses={
        status.HTTP_200_OK: {
            "content": {
                "application/pdf": {},
                "image/png": {},
                "image/jpeg": {},
            },
            "description": "Original file",
        },
        status.HTTP_404_NOT_FOUND: {"description": "Document not found"},
    },
)
async def get_document_file(
    document_id: UUID,
    session: SessionDep,
    storage: FileStorageDep,
    download: Annotated[bool, Query()] = False,
) -> Response:
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    data = await storage.get(document.file_key)
    disposition = "attachment" if download else "inline"
    return Response(
        content=data,
        media_type=document.mime_type,
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(document.filename)}",
            # Files are content-addressed, so the bytes behind a document never change.
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )
