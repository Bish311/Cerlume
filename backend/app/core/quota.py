from datetime import UTC, datetime
from typing import Literal

from app.core.auth import Role
from app.core.cache import CacheClient
from app.core.errors import (
    CerlumeError,
    QuotaExhausted,
    SignInRequired,
    WaitlistedQuotaExhausted,
)

Bucket = Literal["chat", "edit", "search", "upload"]
Subject = Role | Literal["anonymous"]

DAILY_QUOTA: dict[Subject, dict[Bucket, int | None]] = {
    "anonymous": {"search": 20, "chat": 5, "upload": 0, "edit": 0},
    "waitlisted": {"search": 20, "chat": 5, "upload": 0, "edit": 0},
    "demo": {"search": 200, "chat": 50, "upload": 10, "edit": 50},
    "admin": {"search": None, "chat": None, "upload": None, "edit": None},
}
QUOTA_PREFIX = "q"
SECONDS_PER_DAY = 86_400
SIGN_IN_MESSAGE = "daily free limit reached, sign in for more"
WAITLIST_MESSAGE = "daily free limit reached for waitlisted accounts"
QUOTA_MESSAGE = "daily limit reached"


def quota_error(role: Subject) -> CerlumeError:
    if role == "anonymous":
        return SignInRequired(SIGN_IN_MESSAGE)
    if role == "waitlisted":
        return WaitlistedQuotaExhausted(WAITLIST_MESSAGE)
    return QuotaExhausted(QUOTA_MESSAGE)


async def incr_over(client: CacheClient, key: str, ttl_s: int, limit: int) -> bool:
    pipeline = client.pipeline(transaction=True)
    pipeline.incr(key)
    pipeline.expire(key, ttl_s, nx=True)
    results = await pipeline.execute()
    count = results[0]
    return not isinstance(count, int) or count > limit


async def over_quota(
    client: CacheClient, bucket: Bucket, subject: str, role: Subject, now: float
) -> bool:
    limit = DAILY_QUOTA[role][bucket]
    if limit is None:
        return False
    day = datetime.fromtimestamp(now, UTC).date().isoformat()
    key = f"{QUOTA_PREFIX}:{bucket}:{subject}:{day}"
    return await incr_over(client, key, SECONDS_PER_DAY - int(now) % SECONDS_PER_DAY, limit)
