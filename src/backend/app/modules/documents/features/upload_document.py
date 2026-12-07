from dataclasses import dataclass
from datetime import datetime
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents import domain
from app.modules.documents.dependencies import FileStorageDep
from app.modules.documents.domain import DocumentSource, DocumentStatus
from app.modules.documents.events import DocumentReceived
from app.modules.documents.models import Document, StatusHistory
from app.modules.documents.ports import FileStorage
from app.shared.config import SettingsDep
from app.shared.db import SessionDep
from app.shared.outbox import publish

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["documents"])


class EmptyFileError(ValueError):
    pass


class UnsupportedFileTypeError(ValueError):
    pass


@dataclass(frozen=True)
class IntakeResult:
    document: Document
    duplicate: bool


async def receive_document(
    session: AsyncSession,
    storage: FileStorage,
    data: bytes,
    *,
    filename: str | None,
    source: DocumentSource,
    source_ref: str | None = None,
) -> IntakeResult:
    """Stores a new document, or returns the existing one if the same file was received before."""
    if not data:
        raise EmptyFileError
    mime_type = domain.detect_mime_type(data)
    if mime_type is None:
        raise UnsupportedFileTypeError

    sha256 = domain.file_hash(data)
    existing = await _find_by_hash(session, sha256)
    if existing is not None:
        return IntakeResult(existing, duplicate=True)

    # Keys are content-addressed, so a retry or a concurrent duplicate rewrites the same object.
    key = domain.file_key(sha256)
    await storage.put(key, data, mime_type)

    document = Document(
        file_key=key,
        file_hash=sha256,
        filename=domain.clean_filename(filename),
        mime_type=mime_type,
        size_bytes=len(data),
        source=source,
        source_ref=source_ref,
        status=DocumentStatus.RECEIVED,
    )
    session.add(document)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        existing = await _find_by_hash(session, sha256)
        if existing is None:
            raise
        return IntakeResult(existing, duplicate=True)

    session.add(StatusHistory(document_id=document.id, to_status=DocumentStatus.RECEIVED))
    publish(
        session,
        DocumentReceived(document_id=document.id, file_key=key, mime_type=mime_type, source=source),
    )
    await session.commit()
    await session.refresh(document)
    logger.info("document_received", document_id=str(document.id), source=source)
    return IntakeResult(document, duplicate=False)


async def _find_by_hash(session: AsyncSession, sha256: str) -> Document | None:
    return await session.scalar(select(Document).where(Document.file_hash == sha256))


class UploadDocumentResponse(BaseModel):
    id: UUID
    filename: str
    mime_type: str
    size_bytes: int
    status: DocumentStatus
    source: DocumentSource
    created_at: datetime
    duplicate: bool


@router.post(
    "/documents",
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_200_OK: {
            "model": UploadDocumentResponse,
            "description": "The same file was uploaded before; the existing document is returned",
        },
        status.HTTP_413_CONTENT_TOO_LARGE: {"description": "File is too large"},
        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: {"description": "Not a PDF, PNG or JPEG"},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": "File is empty"},
    },
)
async def upload_document(
    file: Annotated[UploadFile, File()],
    response: Response,
    session: SessionDep,
    storage: FileStorageDep,
    settings: SettingsDep,
) -> UploadDocumentResponse:
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is too large")
    try:
        result = await receive_document(
            session, storage, data, filename=file.filename, source=DocumentSource.UPLOAD
        )
    except EmptyFileError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "File is empty") from None
    except UnsupportedFileTypeError:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF, PNG and JPEG files are supported"
        ) from None

    if result.duplicate:
        response.status_code = status.HTTP_200_OK
    document = result.document
    return UploadDocumentResponse(
        id=document.id,
        filename=document.filename,
        mime_type=document.mime_type,
        size_bytes=document.size_bytes,
        status=DocumentStatus(document.status),
        source=DocumentSource(document.source),
        created_at=document.created_at,
        duplicate=result.duplicate,
    )
