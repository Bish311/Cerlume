import asyncpg
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.logging import TRACE_ID_HEADER
from app.main import create_app

GATEWAY_TIMEOUT_STATUS = 504
TRACE_ID_LENGTH = 32
DB_TIMEOUT_MESSAGE = "the database took too long"


def build_client(app: FastAPI) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def get_envelope(app: FastAPI, path: str) -> tuple[int, dict[str, str], str]:
    async with build_client(app) as client:
        response = await client.get(path)
    return response.status_code, response.json(), response.headers[TRACE_ID_HEADER]


async def test_db_timeout_returns_504_envelope(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/slow")
    async def slow() -> None:
        raise TimeoutError("bish1 pool command timed out")

    status, body, trace_id = await get_envelope(app, "/api/slow")
    assert status == GATEWAY_TIMEOUT_STATUS
    assert body["error"] == "db_timeout"
    assert body["message"] == DB_TIMEOUT_MESSAGE
    assert body["trace_id"] == trace_id
    assert len(trace_id) == TRACE_ID_LENGTH


async def test_cancelled_query_returns_504_envelope(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/cancelled")
    async def cancelled() -> None:
        raise asyncpg.QueryCanceledError("canceling statement due to statement timeout")

    status, body, trace_id = await get_envelope(app, "/api/cancelled")
    assert status == GATEWAY_TIMEOUT_STATUS
    assert body["error"] == "db_timeout"
    assert body["message"] == DB_TIMEOUT_MESSAGE
    assert body["trace_id"] == trace_id


@pytest.mark.parametrize("error", [ValueError("bish1"), RuntimeError("bish1")])
async def test_other_errors_stay_internal(settings: Settings, error: Exception) -> None:
    app = create_app(settings)

    @app.get("/api/other")
    async def other() -> None:
        raise error

    async with build_client(app) as client:
        response = await client.get("/api/other")
    assert response.json()["error"] == "internal_error"
