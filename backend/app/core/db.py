import time
from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager

import asyncpg
import httpx
from fastapi import FastAPI
from pgvector.asyncpg import register_vector

from app.core.auth import TokenVerifier
from app.core.cache import QueryCache, create_redis
from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.llm import OpenRouterLlm
from app.core.ratelimit import RateLimiter
from app.core.storage import build_storage
from app.core.supabase_admin import HttpSupabaseAdmin
from app.core.tracing import setup_tracing, teardown_tracing

COMMAND_TIMEOUT_S = 10.0


async def init_connection(connection: asyncpg.Connection) -> None:
    await register_vector(connection)


async def create_pool(dsn: str) -> asyncpg.Pool:
    return await asyncpg.create_pool(
        dsn, statement_cache_size=0, init=init_connection, command_timeout=COMMAND_TIMEOUT_S
    )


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
                app.state.rate_limiter = RateLimiter(
                    app.state.redis, time.time, settings.trusted_proxy_hops
                )
                app.state.token_verifier = TokenVerifier(settings)
                app.state.llm = OpenRouterLlm(settings, app.state.pool)
                stack.push_async_callback(app.state.llm.aclose)
                await app.state.llm.warm()
                http_client = httpx.AsyncClient()
                stack.push_async_callback(http_client.aclose)
                app.state.supabase_admin = HttpSupabaseAdmin(settings, http_client)
                app.state.deps = AppDeps(
                    pool=app.state.pool,
                    llm=app.state.llm,
                    storage=app.state.storage,
                    settings=settings,
                    limiter=app.state.rate_limiter,
                    cache=app.state.query_cache,
                )
                yield
        finally:
            teardown_tracing(provider)

    return lifespan
