from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import asyncpg
from fastapi import FastAPI, Request
from pgvector.asyncpg import register_vector

from app.core.config import Settings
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
        app.state.pool = await create_pool(settings.database_url)
        try:
            yield
        finally:
            await app.state.pool.close()
            teardown_tracing(provider)

    return lifespan
