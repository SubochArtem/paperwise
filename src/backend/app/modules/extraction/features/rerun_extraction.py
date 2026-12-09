from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.modules.documents import public as documents
from app.modules.extraction.events import ExtractionStarted
from app.modules.identity.public import CurrentUserDep
from app.shared.db import SessionDep
from app.shared.outbox import publish

router = APIRouter(tags=["extraction"])


@router.post(
    "/documents/{document_id:uuid}/extraction/rerun",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Document not found"},
        status.HTTP_409_CONFLICT: {"description": "Only failed documents can be rerun"},
    },
)
async def rerun_extraction(
    document_id: UUID, session: SessionDep, user: CurrentUserDep
) -> Response:
    document = await documents.get_visible_document(session, user, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    if not await documents.start_rerun(session, document_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Only failed documents can be rerun")
    publish(
        session,
        ExtractionStarted(
            document_id=document.id, file_key=document.file_key, mime_type=document.mime_type
        ),
    )
    await session.commit()
    return Response(status_code=status.HTTP_202_ACCEPTED)
