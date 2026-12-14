from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi import Depends, FastAPI, Request
from httpx import ASGITransport, AsyncClient

from app.core.auth import AuthUser, TokenVerifier
from app.core.cache import CacheClient, create_redis
from app.core.config import Settings
from app.core.error_handlers import register_error_handlers
from app.core.errors import RateLimited
from app.core.quota import DAILY_QUOTA
from app.core.ratelimit import (
    FAIL_CLOSED,
    LIMITS,
    Bucket,
    RateLimiter,
    client_ip,
    rate_limit,
    subject_key,
)
from tests.api_support import SECRET, headers_for
from tests.db import RedisClient, load_database_env

UNREACHABLE_URL = "redis://localhost:1/0"
IP = "203.0.113.7"
SUBJECT = f"ip:{IP}"
UNAUTHORIZED = 401
ANONYMOUS_CHAT_QUOTA = 5
DAY_SECONDS = 86400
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
        await limiter.check(bucket, SUBJECT, "admin")


async def test_chat_blocks_21st_and_recovers_next_window(redis: RedisClient) -> None:
    clock = FakeClock()
    client = create_redis(load_database_env().test_redis_url)
    try:
        limiter = RateLimiter(client, clock.read)
        await exhaust(limiter, "chat")
        assert await redis.ttl(f"rl:chat:{SUBJECT}:0") > 0
        with pytest.raises(RateLimited):
            await limiter.check("chat", SUBJECT, "admin")
        clock.now = CHAT_WINDOW_S + 1
        await limiter.check("chat", SUBJECT, "admin")
    finally:
        await client.aclose()


async def test_buckets_and_ips_count_separately(redis: RedisClient) -> None:
    client = create_redis(load_database_env().test_redis_url)
    try:
        limiter = RateLimiter(client, FakeClock().read)
        await exhaust(limiter, "upload")
        await limiter.check("search", SUBJECT, "admin")
        await limiter.check("upload", "ip:203.0.113.8", "admin")
        with pytest.raises(RateLimited):
            await limiter.check("upload", SUBJECT, "admin")
    finally:
        await client.aclose()


@pytest.mark.parametrize("url", [UNREACHABLE_URL, ""])
async def test_redis_down_fails_closed_for_chat_and_upload_open_for_search(url: str) -> None:
    client: CacheClient = create_redis(url)
    try:
        limiter = RateLimiter(client, FakeClock().read)
        for bucket in FAIL_CLOSED:
            with pytest.raises(RateLimited):
                await limiter.check(bucket, SUBJECT, "admin")
        await limiter.check("search", SUBJECT, "admin")
    finally:
        await client.aclose()


def test_client_ip_ignores_forwarded_with_zero_hops() -> None:
    assert client_ip(build_request(FORWARDED, (CLIENT_HOST, 1)), 0) == CLIENT_HOST


def test_one_hop_takes_last_entry() -> None:
    assert client_ip(build_request("1.1.1.1, 2.2.2.2", (CLIENT_HOST, 1)), 1) == "2.2.2.2"


def test_two_hops_takes_second_from_right() -> None:
    assert client_ip(build_request("1.1.1.1, 2.2.2.2", (CLIENT_HOST, 1)), 2) == "1.1.1.1"


def test_short_header_falls_back_to_peer() -> None:
    assert client_ip(build_request("1.1.1.1, 2.2.2.2", (CLIENT_HOST, 1)), 3) == CLIENT_HOST
    assert client_ip(build_request("", (CLIENT_HOST, 1)), 1) == CLIENT_HOST
    assert client_ip(build_request(None, (CLIENT_HOST, 1)), 1) == CLIENT_HOST


def test_client_ip_is_unknown_without_a_peer() -> None:
    assert client_ip(build_request(None, None), 0) == "unknown"


def test_subject_key_prefers_the_user() -> None:
    user_id = uuid4()
    assert subject_key(AuthUser(id=user_id, role="demo"), IP) == f"u:{user_id}"
    assert subject_key(None, IP) == SUBJECT
    assert subject_key(AuthUser(id=user_id, role="admin"), IP) == f"u:{user_id}"


def test_subject_key_keys_waitlisted_by_ip() -> None:
    user = AuthUser(id=uuid4(), role="waitlisted")
    assert subject_key(user, IP) == SUBJECT


def test_ipv6_callers_share_a_key_within_a_64() -> None:
    first = subject_key(None, "2001:db8:1:2:aaaa::1")
    second = subject_key(None, "2001:db8:1:2:bbbb::9")
    assert first == second == "ip:2001:db8:1:2::/64"
    waitlisted = AuthUser(id=uuid4(), role="waitlisted")
    assert subject_key(waitlisted, "2001:db8:1:2:cccc::5") == first


def test_ipv6_callers_in_different_64s_stay_separate() -> None:
    assert subject_key(None, "2001:db8:1:2::1") != subject_key(None, "2001:db8:1:3::1")


def test_ipv4_and_unparsable_values_are_unchanged() -> None:
    assert subject_key(None, "198.51.100.4") == "ip:198.51.100.4"
    assert subject_key(None, "unknown") == "ip:unknown"
    assert subject_key(None, "::ffff:198.51.100.4") == "ip:198.51.100.4"


def test_admin_has_no_daily_quota() -> None:
    for bucket in LIMITS:
        assert DAILY_QUOTA["admin"][bucket] is None


def rate_app(settings: Settings, client: CacheClient, clock: FakeClock, hops: int = 0) -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)
    app.state.rate_limiter = RateLimiter(client, clock.read, hops)
    app.state.token_verifier = TokenVerifier(
        settings.model_copy(update={"supabase_jwt_secret": SECRET})
    )

    @app.post("/chat", dependencies=[Depends(rate_limit("chat"))])
    async def chat() -> dict[str, str]:
        return {"status": "ok"}

    return app


async def post_chat(app: FastAPI, headers: dict[str, str]) -> int:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        return (await http.post("/chat", headers=headers)).status_code


async def chat_body(app: FastAPI, headers: dict[str, str]) -> dict[str, str]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        return (await http.post("/chat", headers=headers)).json()


async def test_forged_forwarded_ignored_with_zero_hops(
    settings: Settings, redis: RedisClient
) -> None:
    client = create_redis(load_database_env().test_redis_url)
    try:
        app = rate_app(settings, client, FakeClock())
        for index in range(ANONYMOUS_CHAT_QUOTA):
            forged = {"x-forwarded-for": f"198.51.100.{index}"}
            assert await post_chat(app, forged) == OK_STATUS
        body = await chat_body(app, {"x-forwarded-for": "198.51.100.200"})
        assert body["error"] == "sign_in_required"
    finally:
        await client.aclose()


async def test_anonymous_sixth_chat_requires_sign_in(
    settings: Settings, redis: RedisClient
) -> None:
    client = create_redis(load_database_env().test_redis_url)
    try:
        app = rate_app(settings, client, FakeClock())
        for _ in range(ANONYMOUS_CHAT_QUOTA):
            assert await post_chat(app, {}) == OK_STATUS
        assert await post_chat(app, {}) == UNAUTHORIZED
        assert (await chat_body(app, {}))["error"] == "sign_in_required"
    finally:
        await client.aclose()


async def test_waitlisted_quota_code(settings: Settings, redis: RedisClient) -> None:
    client = create_redis(load_database_env().test_redis_url)
    headers = headers_for(uuid4(), None)
    try:
        app = rate_app(settings, client, FakeClock())
        for _ in range(ANONYMOUS_CHAT_QUOTA):
            assert await post_chat(app, headers) == OK_STATUS
        assert await post_chat(app, headers) == TOO_MANY_REQUESTS
        assert (await chat_body(app, headers))["error"] == "waitlisted_quota"
    finally:
        await client.aclose()


async def test_demo_daily_quota_code(settings: Settings, redis: RedisClient) -> None:
    client = create_redis(load_database_env().test_redis_url)
    user_id = uuid4()
    try:
        app = rate_app(settings, client, FakeClock())
        await redis.set(f"q:chat:u:{user_id}:1970-01-01", str(DAILY_QUOTA["demo"]["chat"]))
        body = await chat_body(app, headers_for(user_id, "demo"))
        assert body["error"] == "daily_quota"
    finally:
        await client.aclose()


async def test_admin_is_never_stopped_by_a_daily_quota(
    settings: Settings, redis: RedisClient
) -> None:
    client = create_redis(load_database_env().test_redis_url)
    headers = headers_for(uuid4(), "admin")
    try:
        app = rate_app(settings, client, FakeClock())
        for _ in range(ANONYMOUS_CHAT_QUOTA + 1):
            assert await post_chat(app, headers) == OK_STATUS
        assert await redis.dbsize() == 1
    finally:
        await client.aclose()


async def test_signed_in_users_on_same_ip_have_separate_limits(
    settings: Settings, redis: RedisClient
) -> None:
    client = create_redis(load_database_env().test_redis_url)
    first = headers_for(uuid4(), "demo")
    second = headers_for(uuid4(), "demo")
    try:
        app = rate_app(settings, client, FakeClock())
        for _ in range(LIMITS["chat"][0]):
            assert await post_chat(app, first) == OK_STATUS
        assert await post_chat(app, first) == TOO_MANY_REQUESTS
        assert await post_chat(app, second) == OK_STATUS
    finally:
        await client.aclose()


async def test_quota_key_expires_at_utc_midnight(redis: RedisClient) -> None:
    clock = FakeClock()
    clock.now = datetime(2026, 12, 14, 10, 0, 0, tzinfo=UTC).timestamp()
    client = create_redis(load_database_env().test_redis_url)
    try:
        limiter = RateLimiter(client, clock.read)
        await limiter.check("chat", SUBJECT, "anonymous")
        ttl = await redis.ttl(f"q:chat:{SUBJECT}:2026-12-14")
        assert 14 * 3600 - 1 <= ttl <= 14 * 3600
        clock.now += DAY_SECONDS
        await limiter.check("chat", SUBJECT, "anonymous")
        assert await redis.get(f"q:chat:{SUBJECT}:2026-12-15") == b"1"
    finally:
        await client.aclose()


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

    await redis.set("rl:upload:ip:127.0.0.1:0", str(UPLOAD_LIMIT))
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
            response = await http.post("/upload")
        assert response.status_code == TOO_MANY_REQUESTS
        body = response.json()
        assert body["error"] == "rate_limited"
        assert body["trace_id"] == trace_id
    finally:
        await client.aclose()


async def test_waitlisted_users_on_one_ip_share_a_counter(
    settings: Settings, redis: RedisClient
) -> None:
    client = create_redis(load_database_env().test_redis_url)
    first = headers_for(uuid4(), None)
    second = headers_for(uuid4(), None)
    try:
        app = rate_app(settings, client, FakeClock())
        for _ in range(ANONYMOUS_CHAT_QUOTA):
            assert await post_chat(app, first) == OK_STATUS
        assert await post_chat(app, second) == TOO_MANY_REQUESTS
        assert (await chat_body(app, second))["error"] == "waitlisted_quota"
    finally:
        await client.aclose()


async def test_demo_users_on_one_ip_do_not_share_a_counter(
    settings: Settings, redis: RedisClient
) -> None:
    client = create_redis(load_database_env().test_redis_url)
    first = headers_for(uuid4(), "demo")
    second = headers_for(uuid4(), "demo")
    try:
        app = rate_app(settings, client, FakeClock())
        for _ in range(ANONYMOUS_CHAT_QUOTA + 1):
            assert await post_chat(app, first) == OK_STATUS
        assert await post_chat(app, second) == OK_STATUS
    finally:
        await client.aclose()
