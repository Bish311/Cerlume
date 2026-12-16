from pathlib import Path

import asyncpg
import pytest
from pydantic import ValidationError

from app.core.cache import (
    CachedQuery,
    DisabledClient,
    QueryCache,
    create_redis,
    normalize_query,
    query_cache_key,
)
from app.core.config import Settings
from app.core.storage import LocalDiskStorage
from app.main import create_app
from tests.db import NO_ENV_FILE, RedisClient, load_database_env

PROMPT_VERSION = "parser-v1"
MODELS = ("live-model", "embed-model")
TTL_S = 86_400
UNREACHABLE_URL = "redis://localhost:1/0"
CACHED = CachedQuery(parsed={"colour": "black", "max_price_cents": 5000}, embedding=[0.5, -0.25])


def text_key(text: str, prompt_version: str = PROMPT_VERSION) -> str:
    return query_cache_key("text", text, prompt_version, MODELS)


def test_normalize_query_lowercases_and_collapses_whitespace() -> None:
    assert normalize_query("  Black \t Lamp\n") == "black lamp"


def test_key_ignores_case_and_spacing() -> None:
    assert text_key("Black  Lamp ") == text_key("black lamp")
    assert text_key("black lamp").startswith("qc:")


def test_image_key_subject_is_not_normalized() -> None:
    upper = query_cache_key("image", "ABC", PROMPT_VERSION, MODELS)
    assert upper != query_cache_key("image", "abc", PROMPT_VERSION, MODELS)


def test_key_changes_with_prompt_version_kind_and_models() -> None:
    base = text_key("black lamp")
    assert text_key("black lamp", "parser-v2") != base
    assert query_cache_key("image", "black lamp", PROMPT_VERSION, MODELS) != base
    assert query_cache_key("text", "black lamp", PROMPT_VERSION, MODELS[:1]) != base


async def test_put_then_get_round_trip(redis: RedisClient) -> None:
    client = create_redis(load_database_env().test_redis_url)
    try:
        cache = QueryCache(client, TTL_S)
        await cache.put("qc:bish1", CACHED)
        assert await cache.get("qc:bish1") == CACHED
        assert await cache.get("qc:missing") is None
    finally:
        await client.aclose()


async def test_put_sets_ttl(redis: RedisClient) -> None:
    client = create_redis(load_database_env().test_redis_url)
    try:
        await QueryCache(client, TTL_S).put("qc:bish1", CACHED)
    finally:
        await client.aclose()
    assert 1 <= await redis.ttl("qc:bish1") <= TTL_S


async def test_none_parsed_round_trips(redis: RedisClient) -> None:
    client = create_redis(load_database_env().test_redis_url)
    try:
        cache = QueryCache(client, TTL_S)
        await cache.put("qc:bish1", CachedQuery(parsed=None, embedding=[1.0]))
        assert await cache.get("qc:bish1") == CachedQuery(parsed=None, embedding=[1.0])
    finally:
        await client.aclose()


async def test_corrupt_entry_is_a_miss(redis: RedisClient) -> None:
    await redis.set("qc:bish1", "not-json")
    client = create_redis(load_database_env().test_redis_url)
    try:
        assert await QueryCache(client, TTL_S).get("qc:bish1") is None
    finally:
        await client.aclose()


async def test_non_utf8_entry_is_a_miss(redis: RedisClient) -> None:
    await redis.set("qc:bish1", b"\xff\xfe\x00")
    client = create_redis(load_database_env().test_redis_url)
    try:
        assert await QueryCache(client, TTL_S).get("qc:bish1") is None
    finally:
        await client.aclose()


async def test_unreachable_redis_is_a_miss_not_an_error() -> None:
    client = create_redis(UNREACHABLE_URL)
    try:
        cache = QueryCache(client, TTL_S)
        assert await cache.get("qc:bish1") is None
        await cache.put("qc:bish1", CACHED)
    finally:
        await client.aclose()


def test_settings_without_redis_url_disable_the_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("REDIS_URL", raising=False)
    isolated = Settings(
        **NO_ENV_FILE,
        database_url="postgresql://bish1:secret@localhost:5432/cerlume_test",
        openrouter_api_key="test-key",
        local_storage_dir=tmp_path,
        public_image_base_url="http://localhost:8000/images",
        supabase_url="http://localhost:54321",
        cors_origins=["http://localhost:5173"],
    )
    assert isolated.redis_url == ""
    assert isinstance(create_redis(isolated.redis_url), DisabledClient)


def test_cached_query_rejects_wrong_shape() -> None:
    with pytest.raises(ValidationError):
        CachedQuery.model_validate_json('{"parsed": 3, "embedding": []}')


@pytest.mark.usefixtures("warm_calls")
async def test_lifespan_wires_storage_and_cache(
    settings: Settings, database_pool: asyncpg.Pool, redis: RedisClient
) -> None:
    env = load_database_env()
    app = create_app(
        settings.model_copy(
            update={"database_url": env.test_database_url, "redis_url": env.test_redis_url}
        )
    )
    async with app.router.lifespan_context(app):
        assert isinstance(app.state.storage, LocalDiskStorage)
        cache: QueryCache = app.state.query_cache
        await cache.put("qc:bish1", CACHED)
        assert await cache.get("qc:bish1") == CACHED


@pytest.mark.usefixtures("warm_calls")
async def test_lifespan_with_empty_redis_url_disables_cache(
    settings: Settings, database_pool: asyncpg.Pool
) -> None:
    env = load_database_env()
    app = create_app(
        settings.model_copy(update={"database_url": env.test_database_url, "redis_url": ""})
    )
    async with app.router.lifespan_context(app):
        cache: QueryCache = app.state.query_cache
        await cache.put("qc:bish1", CACHED)
        assert await cache.get("qc:bish1") is None
