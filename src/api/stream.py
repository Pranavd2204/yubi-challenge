import asyncio
import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from src.api.deps import AuthContext, require_auth
from src.core.events import live_event_bus

router = APIRouter(prefix="/api/v1/stream", tags=["Live Monitoring"])


@router.get("/recent")
def get_recent_stream_events(ctx: AuthContext = Depends(require_auth)) -> list[dict]:
    return live_event_bus.recent_history(org_id=ctx.org_id)


@router.get("/events")
async def stream_events(request: Request, ctx: AuthContext = Depends(require_auth)):
    async def event_generator():
        sub = live_event_bus.subscribe()
        _, q = sub
        try:
            yield f"data: {json.dumps({'event_type': 'STREAM_CONNECTED', 'org_id': ctx.org_id})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=15.0)
                    parsed = json.loads(payload)
                    if parsed.get("org_id") in (None, ctx.org_id):
                        yield f"data: {payload}\n\n"
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            live_event_bus.unsubscribe(sub)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
