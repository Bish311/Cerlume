from urllib.parse import urlsplit

import asyncpg
import pytest
from fastapi import Request

from app.core import db
from app.core.auth import TokenVerifier
from app.core.config import Settings
from app.core.db import COMMAND_TIMEOUT_S, create_pool, get_pool
from app.core.deps import AppDeps, get_deps
from app.core.llm import OpenRouterLlm
from app.core.ratelimit import RateLimiter
from app.main import create_app
from tests.db import RedisClient, insert_fixture_product, load_database_env, reset_schema

PING_RESULT = 1
SHORT_TIMEOUT_S = 0.2
LOCK_KEY = 5150
TEN_SECONDS = 10.0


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
        deps = app.state.deps
        assert isinstance(deps, AppDeps)
        assert isinstance(deps.llm, OpenRouterLlm)
        assert deps.pool is pool
        assert deps.limiter is app.state.rate_limiter
        assert deps.cache is app.state.query_cache
        assert get_deps(Request({"type": "http", "app": app})) is deps
        client = app.state.llm._client
    assert pool.is_closing()
    assert client.is_closed()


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


def swap_database(dsn: str, name: str) -> str:
    return urlsplit(dsn)._replace(path=f"/{name}").geturl()


async def test_reset_schema_refuses_supabase_database() -> None:
    dsn = load_database_env().test_database_url
    probe_name = "bish1_supabase_probe"
    probe_dsn = swap_database(dsn, probe_name)
    admin = await asyncpg.connect(dsn)
    try:
        await admin.execute(f'drop database if exists "{probe_name}" with (force)')
        await admin.execute(f'create database "{probe_name}"')
        probe = await asyncpg.connect(probe_dsn)
        try:
            await probe.execute("create schema auth; create table public.bish1_marker (id int)")
            with pytest.raises(pytest.fail.Exception, match="refusing to reset a Supabase"):
                await reset_schema(probe_dsn)
            assert await probe.fetchval("select to_regclass('public.bish1_marker')") is not None
        finally:
            await probe.close()
    finally:
        await admin.execute(f'drop database if exists "{probe_name}" with (force)')
        await admin.close()


async def test_insert_fixture_product_rejects_unknown_column(pool: asyncpg.Pool) -> None:
    with pytest.raises(pytest.fail.Exception, match="unknown product column"):
        await insert_fixture_product(pool, colourway="walnut")


def test_command_timeout_is_ten_seconds() -> None:
    assert COMMAND_TIMEOUT_S == TEN_SECONDS


async def test_pool_enforces_command_timeout(
    pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(db, "COMMAND_TIMEOUT_S", SHORT_TIMEOUT_S)
    short_pool = await create_pool(load_database_env().test_database_url)
    async with pool.acquire() as holder:
        await holder.execute("select pg_advisory_lock($1)", LOCK_KEY)
        try:
            with pytest.raises(TimeoutError):
                await short_pool.fetchval("select pg_advisory_lock($1)", LOCK_KEY)
        finally:
            await holder.execute("select pg_advisory_unlock($1)", LOCK_KEY)
            await short_pool.close()
