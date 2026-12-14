from collections.abc import Awaitable
from datetime import date
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

import asyncpg
import pytest
import redis.asyncio as aioredis
from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import ENV_ONLY

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "supabase" / "migrations"
EMBEDDING_DIM = 1024
NO_ENV_FILE: dict[str, Any] = {"_env_file": None}
SUPABASE_PROBE_SQL = "select exists(select 1 from pg_namespace where nspname = 'auth')"
REFUSE_SUPABASE_MESSAGE = "refusing to reset a Supabase database"
RESET_SCHEMA_SQL = "drop schema public cascade; create schema public;"
TRUNCATE_SQL = "truncate products, search_events, llm_calls, budget_days"
MISSING_ENV_MESSAGE = (
    "TEST_DATABASE_URL and TEST_REDIS_URL must be set in the environment or backend/.env. "
    "Start the services with: docker compose --profile test up -d test-db redis"
)
PRODUCT_COLUMNS = (
    "source",
    "source_id",
    "title",
    "brand",
    "price_cents",
    "inventory_count",
    "image_key",
    "image_url",
    "image_sha256",
    "category",
    "colour",
    "material",
    "style",
    "shape",
    "details",
    "description",
    "embedding",
    "created_by",
    "visibility",
)


def build_insert_sql() -> str:
    placeholders: list[str] = []
    for index in range(len(PRODUCT_COLUMNS)):
        placeholders.append(f"${index + 1}")
    columns = ", ".join(PRODUCT_COLUMNS)
    return f"insert into products ({columns}) values ({', '.join(placeholders)}) returning id"


INSERT_PRODUCT_SQL = build_insert_sql()


class RedisClient(Protocol):
    def flushdb(self) -> Awaitable[bool]: ...

    def dbsize(self) -> Awaitable[int]: ...

    def ttl(self, name: str) -> Awaitable[int]: ...

    def set(self, name: str, value: str | bytes) -> Awaitable[object]: ...

    def get(self, name: str) -> Awaitable[object]: ...

    def aclose(self) -> Awaitable[None]: ...


def connect_redis(url: str) -> RedisClient:
    return aioredis.from_url(url)


class DatabaseEnv(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    test_database_url: str
    test_redis_url: str


def load_database_env() -> DatabaseEnv:
    try:
        return DatabaseEnv(**ENV_ONLY)
    except ValidationError:
        pytest.fail(MISSING_ENV_MESSAGE, pytrace=False)


async def reset_schema(dsn: str) -> None:
    connection = await asyncpg.connect(dsn)
    try:
        if await connection.fetchval(SUPABASE_PROBE_SQL):
            pytest.fail(REFUSE_SUPABASE_MESSAGE, pytrace=False)
        await connection.execute(RESET_SCHEMA_SQL)
        for migration in sorted(MIGRATIONS_DIR.glob("*.sql")):
            await connection.execute(migration.read_text(encoding="utf-8"))
    finally:
        await connection.close()


async def truncate_tables(pool: asyncpg.Pool) -> None:
    await pool.execute(TRUNCATE_SQL)


def product_defaults() -> dict[str, object]:
    embedding = [0.0] * (EMBEDDING_DIM - 1) + [1.0]
    return {
        "source": "upload",
        "title": "Bish1 Walnut Side Table",
        "price_cents": 12900,
        "inventory_count": 3,
        "image_key": "bish1-walnut-side-table.webp",
        "image_url": "http://localhost:8000/images/bish1-walnut-side-table.webp",
        "embedding": embedding,
        "visibility": "public",
    }


async def insert_fixture_product(pool: asyncpg.Pool, **overrides: object) -> UUID:
    values = product_defaults()
    for key, value in overrides.items():
        if key not in PRODUCT_COLUMNS:
            pytest.fail(f"unknown product column: {key}", pytrace=False)
        values[key] = value
    arguments: list[object] = []
    for column in PRODUCT_COLUMNS:
        arguments.append(values.get(column))
    return await pool.fetchval(INSERT_PRODUCT_SQL, *arguments)


async def seed_budget_day(pool: asyncpg.Pool, day: date, spent: int, reserved: int) -> None:
    await pool.execute(
        "insert into budget_days (day, spent_microusd, reserved_microusd) values ($1, $2, $3)",
        day,
        spent,
        reserved,
    )
