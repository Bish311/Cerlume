import asyncio
import json
from collections.abc import AsyncGenerator
from contextlib import aclosing

from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.errors import CerlumeError
from app.core.logging import get_logger, trace_id_var

SSE_MEDIA_TYPE = "text/event-stream"
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
INTERNAL_CODE = "internal_error"
INTERNAL_MESSAGE = "internal error"

logger = get_logger(__name__)


def sse_event(event: str, data: BaseModel | dict[str, object]) -> str:
    body = data.model_dump(mode="json") if isinstance(data, BaseModel) else data
    return f"event: {event}\ndata: {json.dumps(body)}\n\n"


def error_event(code: str, message: str, trace_id: str) -> str:
    return sse_event("error", {"error": code, "message": message, "trace_id": trace_id})


def report(error: Exception) -> None:
    if isinstance(error, CerlumeError):
        logger.warning("domain error in stream %s: %s", error.code, error)
    else:
        logger.error("unhandled error in stream", exc_info=error)


def failure_frame(error: Exception, trace_id: str) -> str:
    if isinstance(error, CerlumeError):
        return error_event(error.code, error.client_message(), trace_id)
    return error_event(INTERNAL_CODE, INTERNAL_MESSAGE, trace_id)


async def guard_stream(events: AsyncGenerator[str], trace_id: str) -> AsyncGenerator[str]:
    trace_id_var.set(trace_id)
    closing = False
    try:
        async with aclosing(events) as items:
            async for chunk in items:
                try:
                    yield chunk
                except (GeneratorExit, asyncio.CancelledError):
                    closing = True
                    raise
    except Exception as error:
        report(error)
        if not closing:
            yield failure_frame(error, trace_id)


def sse_response(events: AsyncGenerator[str]) -> StreamingResponse:
    guarded = guard_stream(events, trace_id_var.get())
    return StreamingResponse(guarded, media_type=SSE_MEDIA_TYPE, headers=SSE_HEADERS)
