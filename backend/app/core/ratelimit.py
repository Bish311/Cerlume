from collections.abc import Awaitable, Callable
from typing import Literal

from fastapi import Request
from redis.exceptions import RedisError

from app.core.cache import CacheClient
from app.core.errors import RateLimited
from app.core.logging import get_logger

Bucket = Literal["chat", "edit", "search", "upload"]

LIMITS: dict[Bucket, tuple[int, int]] = {
    "chat": (20, 3600),
    "edit": (20, 3600),
    "search": (60, 3600),
    "upload": (5, 3600),
}
FAIL_CLOSED: frozenset[Bucket] = frozenset({"chat", "edit", "upload"})
KEY_PREFIX = "rl"
FORWARDED_HEADER = "x-forwarded-for"
UNKNOWN_IP = "unknown"
LIMIT_MESSAGE = "rate limit exceeded"
UNAVAILABLE_MESSAGE = "rate limiter unavailable"

logger = get_logger(__name__)


class RateLimiter:
    def __init__(self, client: CacheClient, clock: Callable[[], float]) -> None:
        self._client = client
        self._clock = clock

    async def check(self, bucket: Bucket, ip: str) -> None:
        limit, window_s = LIMITS[bucket]
        key = f"{KEY_PREFIX}:{bucket}:{ip}:{int(self._clock() // window_s)}"
        try:
            pipeline = self._client.pipeline(transaction=True)
            pipeline.incr(key)
            pipeline.expire(key, window_s, nx=True)
            results = await pipeline.execute()
        except (RedisError, TimeoutError) as error:
            logger.warning("rate limiter redis failure on %s: %s", bucket, error)
            if bucket in FAIL_CLOSED:
                raise RateLimited(UNAVAILABLE_MESSAGE) from error
            return
        count = results[0]
        if not isinstance(count, int) or count > limit:
            raise RateLimited(LIMIT_MESSAGE)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get(FORWARDED_HEADER, "").split(",")[-1].strip()
    if forwarded:
        return forwarded
    if request.client is None:
        return UNKNOWN_IP
    return request.client.host


def rate_limit(bucket: Bucket) -> Callable[[Request], Awaitable[None]]:
    async def enforce(request: Request) -> None:
        limiter: RateLimiter = request.app.state.rate_limiter
        await limiter.check(bucket, client_ip(request))

    return enforce
