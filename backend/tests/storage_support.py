from datetime import UTC, datetime, timedelta

from app.core.storage import Storage

LISTING_MARGIN = timedelta(minutes=1)


async def all_keys(storage: Storage, prefix: str) -> list[str]:
    return await storage.list_keys(prefix, datetime.now(UTC) + LISTING_MARGIN)
