from collections.abc import AsyncGenerator, AsyncIterable

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.modules.documents.notifications import STATUS_CHANNEL, DocumentStatusChanged
from app.modules.identity.public import CurrentUser, CurrentUserDep, sees_all_data
from app.shared.pg_notify import PgListener, PgListenerDep

router = APIRouter(tags=["documents"])

RECONNECT_DELAY_MS = 3000


async def status_events(listener: PgListener, user: CurrentUser) -> AsyncGenerator[ServerSentEvent]:
    all_documents = sees_all_data(user)
    async with listener.subscribe(STATUS_CHANNEL) as subscription:
        # Sent once the subscription is active, so the client reloads anything missed before it.
        yield ServerSentEvent(event="ready", raw_data="{}", retry=RECONNECT_DELAY_MS)
        async for payload in subscription:
            if (
                all_documents
                or DocumentStatusChanged.model_validate_json(payload).owner_id == user.id
            ):
                yield ServerSentEvent(event="status", raw_data=payload)


# Excluded from OpenAPI: FastAPI describes SSE with `itemSchema` (OpenAPI 3.2), which orval rejects;
# the frontend reads this stream with EventSource, not the generated client.
@router.get("/documents/stream", response_class=EventSourceResponse, include_in_schema=False)
async def stream_document_statuses(
    listener: PgListenerDep, user: CurrentUserDep
) -> AsyncIterable[ServerSentEvent]:
    async for event in status_events(listener, user):
        yield event
