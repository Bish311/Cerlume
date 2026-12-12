import pytest

from app.core.cache import KEY_PREFIX, create_flush_client, flush_query_cache
from app.core.errors import CacheFlushFailure
from tests.db import RedisClient, load_database_env

CACHED_KEYS = 1200
KEPT_KEYS = ("limit:Bish1", "other:Bishwayan2")
UNREACHABLE_URL = "redis://localhost:1/0"


async def test_flush_removes_every_query_key_in_batches_and_keeps_others(
    redis: RedisClient,
) -> None:
    for number in range(CACHED_KEYS):
        await redis.set(f"{KEY_PREFIX}{number}", "cached")
    for name in KEPT_KEYS:
        await redis.set(name, "kept")
    client = create_flush_client(load_database_env().test_redis_url)
    try:
        assert await flush_query_cache(client) == CACHED_KEYS
    finally:
        await client.aclose()
    assert await redis.dbsize() == len(KEPT_KEYS)


async def test_flush_on_an_empty_cache_removes_nothing(redis: RedisClient) -> None:
    client = create_flush_client(load_database_env().test_redis_url)
    try:
        assert await flush_query_cache(client) == 0
    finally:
        await client.aclose()
    assert await redis.dbsize() == 0


async def test_flush_reports_an_unreachable_redis() -> None:
    client = create_flush_client(UNREACHABLE_URL)
    try:
        with pytest.raises(CacheFlushFailure):
            await flush_query_cache(client)
    finally:
        await client.aclose()
