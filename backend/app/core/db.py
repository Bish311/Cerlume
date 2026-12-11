import time
from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager

import asyncpg
from fastapi import FastAPI, Request
from pgvector.asyncpg import register_vector

from app.core.auth import TokenVerifier
from app.core.cache import QueryCache, create_redis
from app.core.config import Settings
from app.core.ratelimit import RateLimiter
from app.core.storage import build_storage
from app.core.tracing import setup_tracing, teardown_tracing


async def init_connection(connection: asyncpg.Connection) -> None:
    await register_vector(connection)


async def create_pool(dsn: str) -> asyncpg.Pool:
    return await asyncpg.create_pool(dsn, statement_cache_size=0, init=init_connection)


def get_pool(request: Request) -> asyncpg.Pool:
    return request.app.state.pool


def build_lifespan(
    settings: Settings,
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        provider = setup_tracing(settings)
        try:
            async with AsyncExitStack() as stack:
                app.state.pool = await create_pool(settings.database_url)
                stack.push_async_callback(app.state.pool.close)
                app.state.storage = build_storage(settings)
                await app.state.storage.open()
                stack.push_async_callback(app.state.storage.aclose)
                app.state.redis = create_redis(settings.redis_url)
                stack.push_async_callback(app.state.redis.aclose)
                app.state.query_cache = QueryCache(app.state.redis, settings.query_cache_ttl_s)
                app.state.rate_limiter = RateLimiter(app.state.redis, time.time)
                app.state.token_verifier = TokenVerifier(settings)
                yield
        finally:
            teardown_tracing(provider)

    return lifespan
