import hashlib
import json
from collections.abc import Awaitable
from typing import Literal, Protocol, cast

import redis.asyncio as aioredis
from pydantic import BaseModel, ValidationError
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError

from app.core.errors import CacheFlushFailure
from app.core.logging import get_logger

CACHE_TIMEOUT_S = 0.2
KEY_PREFIX = "qc:"
DISABLED_MESSAGE = "redis is disabled"
FLUSH_SCAN_COUNT = 500
FLUSH_START_CURSOR = 0
FLUSH_TIMEOUT_S = 5.0

logger = get_logger(__name__)


class CounterPipeline(Protocol):
    def incr(self, name: str) -> object: ...

    def expire(self, name: str, time: int, nx: bool = False) -> object: ...

    def execute(self) -> Awaitable[list[object]]: ...


class CacheClient(Protocol):
    def get(self, name: str) -> Awaitable[object]: ...

    def set(self, name: str, value: str, ex: int) -> Awaitable[object]: ...

    def pipeline(self, transaction: bool = True) -> CounterPipeline: ...

    def aclose(self) -> Awaitable[None]: ...


class FlushClient(Protocol):
    def scan(self, cursor: int, match: str, count: int) -> Awaitable[tuple[int, list[str]]]: ...

    def delete(self, *names: str) -> Awaitable[int]: ...

    def aclose(self) -> Awaitable[None]: ...


class DisabledClient:
    async def get(self, name: str) -> object:
        return None

    async def set(self, name: str, value: str, ex: int) -> object:
        return None

    def pipeline(self, transaction: bool = True) -> CounterPipeline:
        raise RedisConnectionError(DISABLED_MESSAGE)

    async def aclose(self) -> None:
        return None


def create_redis(url: str) -> CacheClient:
    if not url:
        return DisabledClient()
    return aioredis.from_url(
        url,
        decode_responses=True,
        encoding_errors="replace",
        socket_timeout=CACHE_TIMEOUT_S,
        socket_connect_timeout=CACHE_TIMEOUT_S,
        retry=Retry(NoBackoff(), 0),
    )


def normalize_query(text: str) -> str:
    return " ".join(text.lower().split())


def query_cache_key(
    kind: Literal["text", "image"],
    subject: str,
    prompt_version: str,
    model_ids: tuple[str, ...],
) -> str:
    normalized = normalize_query(subject) if kind == "text" else subject
    material = json.dumps([kind, normalized, prompt_version, list(model_ids)])
    return KEY_PREFIX + hashlib.sha256(material.encode("utf-8")).hexdigest()


class CachedQuery(BaseModel):
    parsed: dict[str, object] | None
    embedding: list[float]


class QueryCache:
    def __init__(self, client: CacheClient, ttl_s: int) -> None:
        self._client = client
        self._ttl_s = ttl_s

    async def get(self, key: str) -> CachedQuery | None:
        try:
            raw = await self._client.get(key)
            if not isinstance(raw, str):
                return None
            return CachedQuery.model_validate_json(raw)
        except (RedisError, TimeoutError, ValidationError) as error:
            logger.warning("query cache get failed: %s", error)
            return None

    async def put(self, key: str, value: CachedQuery) -> None:
        try:
            await self._client.set(key, value.model_dump_json(), ex=self._ttl_s)
        except (RedisError, TimeoutError) as error:
            logger.warning("query cache put failed: %s", error)


def create_flush_client(url: str) -> FlushClient:
    client = aioredis.from_url(url, decode_responses=True, socket_timeout=FLUSH_TIMEOUT_S)
    return cast(FlushClient, client)


async def flush_query_cache(client: FlushClient) -> int:
    removed = 0
    cursor = FLUSH_START_CURSOR
    try:
        while True:
            cursor, keys = await client.scan(cursor, KEY_PREFIX + "*", FLUSH_SCAN_COUNT)
            if keys:
                removed += await client.delete(*keys)
            if cursor == FLUSH_START_CURSOR:
                return removed
    except (RedisError, TimeoutError) as error:
        raise CacheFlushFailure(f"could not flush the query cache: {error}") from error
