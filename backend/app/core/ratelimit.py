import ipaddress
from collections.abc import Awaitable, Callable

from fastapi import Request
from redis.exceptions import RedisError

from app.core.auth import AuthUser, optional_user
from app.core.cache import CacheClient
from app.core.errors import RateLimited
from app.core.logging import get_logger
from app.core.quota import Bucket, Subject, incr_over, over_quota, quota_error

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
IPV6_PREFIX_BITS = 64
IPV6_VERSION = 6
LIMIT_MESSAGE = "rate limit exceeded"
UNAVAILABLE_MESSAGE = "rate limiter unavailable"

logger = get_logger(__name__)


class RateLimiter:
    def __init__(self, client: CacheClient, clock: Callable[[], float], hops: int = 0) -> None:
        self._client = client
        self._clock = clock
        self.hops = hops

    async def check(self, bucket: Bucket, subject: str, role: Subject) -> None:
        if await self._guard(bucket, self._over_burst(bucket, subject)):
            raise RateLimited(LIMIT_MESSAGE)
        if await self._guard(
            bucket, over_quota(self._client, bucket, subject, role, self._clock())
        ):
            raise quota_error(role)

    async def _over_burst(self, bucket: Bucket, subject: str) -> bool:
        limit, window_s = LIMITS[bucket]
        key = f"{KEY_PREFIX}:{bucket}:{subject}:{int(self._clock() // window_s)}"
        return await incr_over(self._client, key, window_s, limit)

    async def _guard(self, bucket: Bucket, over: Awaitable[bool]) -> bool:
        try:
            return await over
        except (RedisError, TimeoutError) as error:
            logger.warning("rate limiter redis failure on %s: %s", bucket, error)
            if bucket in FAIL_CLOSED:
                raise RateLimited(UNAVAILABLE_MESSAGE) from error
            return False


def client_ip(request: Request, hops: int) -> str:
    peer = UNKNOWN_IP if request.client is None else request.client.host
    entries = request.headers.get(FORWARDED_HEADER, "").split(",")
    if hops < 1 or len(entries) < hops:
        return peer
    return entries[-hops].strip() or peer


def network_key(ip: str) -> str:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == IPV6_VERSION:
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network((address, IPV6_PREFIX_BITS), strict=False))
    return ip


def subject_key(user: AuthUser | None, ip: str) -> str:
    if user is None or user.role == "waitlisted":
        return f"ip:{network_key(ip)}"
    return f"u:{user.id}"


def rate_limit(bucket: Bucket) -> Callable[[Request], Awaitable[None]]:
    async def enforce(request: Request) -> None:
        limiter: RateLimiter = request.app.state.rate_limiter
        user = await optional_user(request)
        subject = subject_key(user, client_ip(request, limiter.hops))
        await limiter.check(bucket, subject, "anonymous" if user is None else user.role)

    return enforce
