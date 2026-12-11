from collections.abc import AsyncGenerator

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.errors import NotFound
from app.core.logging import trace_id_var
from app.core.sse import guard_stream, sse_event, sse_response
from app.ingestion.schemas import StepEvent
from tests.api_support import BASE_URL, event_names, parse_sse

TRACE_ID = "trace-bish1"


async def failing_domain() -> AsyncGenerator[str]:
    yield sse_event("status", {"text": "start"})
    raise NotFound("bish1 table missing")


async def failing_unknown() -> AsyncGenerator[str]:
    raise RuntimeError("bish1 secret detail")
    yield ""


class Probe:
    closed = False


async def watched(probe: Probe) -> AsyncGenerator[str]:
    try:
        yield sse_event("status", {"text": "start"})
        yield sse_event("status", {"text": "more"})
    finally:
        probe.closed = True


async def test_closing_guard_closes_inner_stream() -> None:
    probe = Probe()
    guarded = guard_stream(watched(probe), TRACE_ID)
    await anext(guarded)
    await guarded.aclose()
    assert probe.closed


def test_sse_event_formats_model_and_dict() -> None:
    step = StepEvent(step="embed", status="done")
    assert sse_event("step", step) == (
        'event: step\ndata: {"step": "embed", "status": "done", "detail": ""}\n\n'
    )
    assert sse_event("status", {"text": "hi"}) == 'event: status\ndata: {"text": "hi"}\n\n'


async def fetch(stream: AsyncGenerator[str], trace_id: str) -> tuple[str, str]:
    app = FastAPI()
    token = trace_id_var.set(trace_id)

    @app.get("/stream")
    async def stream_route() -> object:
        return sse_response(stream)

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
            response = await client.get("/stream")
    finally:
        trace_id_var.reset(token)
    return response.headers["content-type"], response.text


async def test_domain_error_becomes_error_event() -> None:
    content_type, body = await fetch(failing_domain(), TRACE_ID)
    frames = parse_sse(body)
    assert content_type.startswith("text/event-stream")
    assert event_names(frames) == ["status", "error"]
    assert frames[1].data == {
        "error": "not_found",
        "message": "bish1 table missing",
        "trace_id": TRACE_ID,
    }


async def test_unknown_error_never_leaks_text() -> None:
    _, body = await fetch(failing_unknown(), TRACE_ID)
    frames = parse_sse(body)
    assert frames[0].data == {
        "error": "internal_error",
        "message": "internal error",
        "trace_id": TRACE_ID,
    }
    assert "secret" not in body
