from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.errors import DuplicateImage, LlmUnavailable
from app.core.logging import TRACE_ID_HEADER
from app.main import create_app

TRACE_ID_LENGTH = 32
OK_STATUS = 200
CONFLICT_STATUS = 409
INTERNAL_STATUS = 500
BAD_GATEWAY_STATUS = 502
UNPROCESSABLE_STATUS = 422


def build_client(app: FastAPI) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_health_returns_ok(settings: Settings) -> None:
    async with build_client(create_app(settings)) as client:
        response = await client.get("/api/health")
    assert response.status_code == OK_STATUS
    assert response.json() == {"status": "ok"}
    assert len(response.headers["X-Trace-Id"]) == TRACE_ID_LENGTH


async def test_domain_error_maps_to_json(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/boom")
    async def boom() -> None:
        raise DuplicateImage("x")

    async with build_client(app) as client:
        response = await client.get("/api/boom")
    body = response.json()
    assert response.status_code == CONFLICT_STATUS
    assert body["error"] == "duplicate_image"
    assert body["message"] == "x"
    assert body["trace_id"] == response.headers["X-Trace-Id"]


async def test_llm_error_envelope_hides_provider_text(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/llm")
    async def llm() -> None:
        raise LlmUnavailable("502: bish1 provider text")

    async with build_client(app) as client:
        response = await client.get("/api/llm")
    body = response.json()
    assert response.status_code == BAD_GATEWAY_STATUS
    assert body["error"] == "llm_unavailable"
    assert body["message"] == "the language model is unavailable"


async def test_unhandled_error_returns_envelope_with_cors_and_trace(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/crash")
    async def crash() -> None:
        raise RuntimeError("bish1 exploded")

    origin = settings.cors_origins[0]
    async with build_client(app) as client:
        response = await client.get("/api/crash", headers={"Origin": origin})
    body = response.json()
    assert response.status_code == INTERNAL_STATUS
    assert body["error"] == "internal_error"
    assert body["message"] == "internal error"
    assert body["trace_id"] == response.headers[TRACE_ID_HEADER]
    assert len(body["trace_id"]) == TRACE_ID_LENGTH
    assert response.headers["access-control-allow-origin"] == origin


async def test_validation_error_uses_envelope(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/items/{item_id}")
    async def item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    async with build_client(app) as client:
        response = await client.get("/api/items/walnut-table")
    body = response.json()
    assert response.status_code == UNPROCESSABLE_STATUS
    assert body["error"] == "invalid_request"
    assert "item_id" in body["message"]
    assert body["trace_id"] == response.headers[TRACE_ID_HEADER]
