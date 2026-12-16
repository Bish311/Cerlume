from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio

from app.core.config import Settings
from app.core.db import create_pool
from app.core.llm import OpenRouterLlm
from app.core.logging import trace_id_var
from tests.db import (
    NO_ENV_FILE,
    RedisClient,
    connect_redis,
    load_database_env,
    reset_schema,
    truncate_tables,
)

TRACE_ID = "trace-bish1"


@pytest.fixture
def trace_id() -> Iterator[str]:
    token = trace_id_var.set(TRACE_ID)
    yield TRACE_ID
    trace_id_var.reset(token)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


@pytest.fixture
def warm_calls(monkeypatch: pytest.MonkeyPatch) -> list[OpenRouterLlm]:
    calls: list[OpenRouterLlm] = []

    async def record(self: OpenRouterLlm) -> None:
        calls.append(self)

    monkeypatch.setattr(OpenRouterLlm, "warm", record)
    return calls


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        **NO_ENV_FILE,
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
    await client.flushdb()
    await client.aclose()
