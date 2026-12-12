from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from time import time

from app.core.cache import QueryCache, create_redis
from app.core.config import Settings
from app.core.db import create_pool
from app.core.deps import AppDeps
from app.core.llm import OpenRouterLlm
from app.core.ratelimit import RateLimiter
from app.core.storage import build_storage


@asynccontextmanager
async def open_deps(settings: Settings) -> AsyncGenerator[AppDeps]:
    async with AsyncExitStack() as stack:
        pool = await create_pool(settings.database_url)
        stack.push_async_callback(pool.close)
        storage = build_storage(settings)
        await storage.open()
        stack.push_async_callback(storage.aclose)
        redis = create_redis(settings.redis_url)
        stack.push_async_callback(redis.aclose)
        llm = OpenRouterLlm(settings, pool)
        stack.push_async_callback(llm.aclose)
        yield AppDeps(
            pool=pool,
            llm=llm,
            storage=storage,
            settings=settings,
            limiter=RateLimiter(redis, time),
            cache=QueryCache(redis, settings.query_cache_ttl_s),
        )
