import asyncpg
from fastapi import Request

from app.core.auth import TokenVerifier
from app.core.config import Settings
from app.core.db import get_pool
from app.core.ratelimit import RateLimiter
from app.main import create_app
from tests.db import RedisClient, load_database_env

PING_RESULT = 1


async def test_lifespan_opens_and_closes_pool(
    settings: Settings, database_pool: asyncpg.Pool
) -> None:
    env = load_database_env()
    app = create_app(
        settings.model_copy(
            update={"database_url": env.test_database_url, "redis_url": env.test_redis_url}
        )
    )
    async with app.router.lifespan_context(app):
        pool: asyncpg.Pool = app.state.pool
        assert await pool.fetchval("select 1") == PING_RESULT
        assert isinstance(app.state.rate_limiter, RateLimiter)
        assert isinstance(app.state.token_verifier, TokenVerifier)
    assert pool.is_closing()


async def test_get_pool_reads_app_state(settings: Settings) -> None:
    app = create_app(settings)
    sentinel = object()
    app.state.pool = sentinel
    request = Request({"type": "http", "app": app})
    assert get_pool(request) is sentinel


async def test_redis_fixture_is_flushed(redis: RedisClient) -> None:
    assert await redis.dbsize() == 0
    await redis.set("bish1:key", "value")
    assert await redis.dbsize() == 1
