"""College-scoped Server-Sent Event endpoint."""

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse, ServerSentEvent

from app.dependencies import require_admin
from app.models import User
from app.services.events import subscribe

router = APIRouter(tags=["stream"])


@router.get("/api/stream")
async def event_stream(admin: User = Depends(require_admin)) -> EventSourceResponse:
    async def events():
        async for event_name in subscribe(admin.college_id):
            yield ServerSentEvent(event=event_name, data="{}")

    return EventSourceResponse(events())
