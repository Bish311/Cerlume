import pytest
from fastapi import Depends, FastAPI, Request
from httpx import ASGITransport, AsyncClient

from app.core.cache import CacheClient, create_redis
from app.core.error_handlers import register_error_handlers
from app.core.errors import RateLimited
from app.core.ratelimit import (
    FAIL_CLOSED,
    LIMITS,
    Bucket,
    RateLimiter,
    client_ip,
    rate_limit,
)
from tests.db import RedisClient, load_database_env

UNREACHABLE_URL = "redis://localhost:1/0"
IP = "203.0.113.7"
CHAT_LIMIT = 20
CHAT_WINDOW_S = 3600
UPLOAD_LIMIT = 5
TOO_MANY_REQUESTS = 429
OK_STATUS = 200
FORWARDED = "198.51.100.4, 198.51.100.9"
CLIENT_HOST = "203.0.113.21"


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def read(self) -> float:
        return self.now


def build_request(forwarded: str | None, client: tuple[str, int] | None) -> Request:
    headers: list[tuple[bytes, bytes]] = []
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode()))
    return Request({"type": "http", "headers": headers, "client": client})


async def exhaust(limiter: RateLimiter, bucket: Bucket) -> None:
    for _ in range(LIMITS[bucket][0]):
        await limiter.check(bucket, IP)


async def test_chat_blocks_21st_and_recovers_next_window(redis: RedisClient) -> None:
    clock = FakeClock()
    client = create_redis(load_database_env().test_redis_url)
    try:
        limiter = RateLimiter(client, clock.read)
        await exhaust(limiter, "chat")
        assert await redis.ttl(f"rl:chat:{IP}:0") > 0
        with pytest.raises(RateLimited):
            await limiter.check("chat", IP)
        clock.now = CHAT_WINDOW_S + 1
        await limiter.check("chat", IP)
    finally:
        await client.aclose()


async def test_buckets_and_ips_count_separately(redis: RedisClient) -> None:
    client = create_redis(load_database_env().test_redis_url)
    try:
        limiter = RateLimiter(client, FakeClock().read)
        await exhaust(limiter, "upload")
        await limiter.check("search", IP)
        await limiter.check("upload", "203.0.113.8")
        with pytest.raises(RateLimited):
            await limiter.check("upload", IP)
    finally:
        await client.aclose()


@pytest.mark.parametrize("url", [UNREACHABLE_URL, ""])
async def test_redis_down_fails_closed_for_chat_and_upload_open_for_search(url: str) -> None:
    client: CacheClient = create_redis(url)
    try:
        limiter = RateLimiter(client, FakeClock().read)
        for bucket in FAIL_CLOSED:
            with pytest.raises(RateLimited):
                await limiter.check(bucket, IP)
        await limiter.check("search", IP)
    finally:
        await client.aclose()


def test_client_ip_prefers_last_forwarded_entry() -> None:
    assert client_ip(build_request(FORWARDED, (CLIENT_HOST, 1))) == "198.51.100.9"


def test_client_ip_falls_back_to_peer_then_unknown() -> None:
    assert client_ip(build_request("", (CLIENT_HOST, 1))) == CLIENT_HOST
    assert client_ip(build_request(None, (CLIENT_HOST, 1))) == CLIENT_HOST
    assert client_ip(build_request(None, None)) == "unknown"


async def test_dependency_returns_error_envelope_over_limit(
    redis: RedisClient, trace_id: str
) -> None:
    client = create_redis(load_database_env().test_redis_url)
    app = FastAPI()
    register_error_handlers(app)
    app.state.rate_limiter = RateLimiter(client, FakeClock().read)

    @app.post("/upload", dependencies=[Depends(rate_limit("upload"))])
    async def upload() -> dict[str, str]:
        return {"status": "ok"}

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
            for _ in range(UPLOAD_LIMIT):
                assert (await http.post("/upload")).status_code == OK_STATUS
            response = await http.post("/upload")
        assert response.status_code == TOO_MANY_REQUESTS
        body = response.json()
        assert body["error"] == "rate_limited"
        assert body["trace_id"] == trace_id
    finally:
        await client.aclose()
