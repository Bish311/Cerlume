from collections.abc import AsyncIterator

import asyncpg

from app.core.config import Settings
from app.core.logging import TRACE_ID_HEADER
from app.ingestion.images import MAX_UPLOAD_BYTES
from tests.api_support import UPLOAD_PATH, admin_headers, api_client
from tests.db import RedisClient
from tests.fakes import FakeLlm
from tests.search_support import parse_script, post_search, seed_lamps, wire

MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 1024 * 1024
CHUNK_BYTES = 1024 * 1024
OK = 200
TOO_LARGE = 413
ORIGIN = "http://localhost:5173"
BOUNDARY_TYPE = "multipart/form-data; boundary=bish1"
PART_HEAD = (
    b'--bish1\r\nContent-Disposition: form-data; name="image"; filename="a.png"\r\n'
    b"Content-Type: image/png\r\n\r\n"
)


async def endless_chunks() -> AsyncIterator[bytes]:
    yield PART_HEAD
    for _ in range(MAX_REQUEST_BYTES // CHUNK_BYTES + 2):
        yield b"x" * CHUNK_BYTES


async def test_declared_length_over_cap_is_rejected(settings: Settings, pool: asyncpg.Pool) -> None:
    headers = {"Content-Length": str(MAX_REQUEST_BYTES + 1), "Origin": ORIGIN}
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.post(UPLOAD_PATH, content=b"", headers=headers)
    assert response.status_code == TOO_LARGE
    assert response.json()["error"] == "upload_too_large"
    assert response.headers[TRACE_ID_HEADER] == response.json()["trace_id"]
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert response.headers["x-content-type-options"] == "nosniff"


async def test_chunked_body_over_cap_is_rejected(settings: Settings, pool: asyncpg.Pool) -> None:
    headers = {**admin_headers(), "Content-Type": BOUNDARY_TYPE}
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.post(UPLOAD_PATH, content=endless_chunks(), headers=headers)
    assert response.status_code == TOO_LARGE
    assert response.json()["error"] == "upload_too_large"
    assert TRACE_ID_HEADER in response.headers


async def test_small_body_passes(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
        response = await post_search(api, {"text": "lamp"})
    assert response.status_code == OK
