from dataclasses import dataclass

import asyncpg
from fastapi import Request

from app.core.cache import QueryCache
from app.core.config import Settings
from app.core.llm_types import LlmClient
from app.core.ratelimit import RateLimiter
from app.core.storage import Storage


@dataclass(frozen=True)
class AppDeps:
    pool: asyncpg.Pool
    llm: LlmClient
    storage: Storage
    settings: Settings
    limiter: RateLimiter
    cache: QueryCache


def get_deps(request: Request) -> AppDeps:
    return request.app.state.deps
