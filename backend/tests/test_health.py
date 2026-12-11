from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.errors import DuplicateImage
from app.main import create_app

TRACE_ID_LENGTH = 32
OK_STATUS = 200
CONFLICT_STATUS = 409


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
