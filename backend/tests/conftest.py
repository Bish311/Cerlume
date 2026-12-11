from collections.abc import AsyncIterator
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio

from app.core.config import Settings
from app.core.db import create_pool
from tests.db import RedisClient, connect_redis, load_database_env, reset_schema, truncate_tables


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url="postgresql://bish1:secret@localhost:5432/cerlume_test",
        openrouter_api_key="test-key",
        local_storage_dir=tmp_path,
        public_image_base_url="http://localhost:8000/images",
        supabase_url="http://localhost:54321",
        cors_origins=["http://localhost:5173"],
    )


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def database_pool() -> AsyncIterator[asyncpg.Pool]:
    dsn = load_database_env().test_database_url
    await reset_schema(dsn)
    pool = await create_pool(dsn)
    yield pool
    await pool.close()


@pytest_asyncio.fixture(loop_scope="session")
async def pool(database_pool: asyncpg.Pool) -> asyncpg.Pool:
    await truncate_tables(database_pool)
    return database_pool


@pytest_asyncio.fixture(loop_scope="session")
async def redis() -> AsyncIterator[RedisClient]:
    client = connect_redis(load_database_env().test_redis_url)
    await client.flushdb()
    yield client
    await client.aclose()
