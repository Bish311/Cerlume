from datetime import datetime, timedelta

from pydantic import BaseModel

from app.catalog.repo import delete_private, list_image_keys
from app.core.deps import AppDeps
from app.core.errors import InvalidKey, StorageFailure
from app.core.logging import get_logger
from app.core.storage_key import card_name
from app.ingestion.nodes_finish import IMAGE_PREFIX
from app.search.repo_events import scrub_search_text

SWEEP_GRACE = timedelta(minutes=15)
SEARCH_TEXT_RETENTION_DAYS = 30

logger = get_logger(__name__)


class ResetReport(BaseModel):
    deleted_products: int
    deleted_orphans: int
    scrubbed_searches: int


async def remove_key(deps: AppDeps, key: str) -> bool:
    try:
        await deps.storage.delete(key)
    except (StorageFailure, InvalidKey):
        logger.exception("could not delete stored image %s", key)
        return False
    return True


async def sweep_orphans(deps: AppDeps, now: datetime) -> int:
    listed = await deps.storage.list_keys(IMAGE_PREFIX, now - SWEEP_GRACE)
    kept: set[str] = set()
    for key in await list_image_keys(deps.pool):
        kept.update((key, card_name(key)))
    removed = 0
    for key in listed:
        if key not in kept and await remove_key(deps, key):
            removed += 1
    return removed


async def reset_demo(deps: AppDeps, now: datetime) -> ResetReport:
    keys = await delete_private(deps.pool)
    for key in keys:
        await remove_key(deps, key)
        await remove_key(deps, card_name(key))
    orphans = await sweep_orphans(deps, now)
    cutoff = now - timedelta(days=SEARCH_TEXT_RETENTION_DAYS)
    scrubbed = await scrub_search_text(deps.pool, cutoff)
    return ResetReport(
        deleted_products=len(keys), deleted_orphans=orphans, scrubbed_searches=scrubbed
    )
