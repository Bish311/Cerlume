from datetime import datetime, timedelta

from pydantic import BaseModel

from app.catalog.repo import delete_private, list_image_keys
from app.core.deps import AppDeps
from app.core.errors import InvalidKey, StorageFailure
from app.core.logging import get_logger
from app.ingestion.nodes_finish import IMAGE_PREFIX

SWEEP_GRACE = timedelta(minutes=15)

logger = get_logger(__name__)


class ResetReport(BaseModel):
    deleted_products: int
    deleted_orphans: int


async def remove_key(deps: AppDeps, key: str) -> bool:
    try:
        await deps.storage.delete(key)
    except (StorageFailure, InvalidKey):
        logger.exception("could not delete stored image %s", key)
        return False
    return True


async def sweep_orphans(deps: AppDeps, now: datetime) -> int:
    listed = await deps.storage.list_keys(IMAGE_PREFIX, now - SWEEP_GRACE)
    kept = await list_image_keys(deps.pool)
    removed = 0
    for key in listed:
        if key not in kept and await remove_key(deps, key):
            removed += 1
    return removed


async def reset_demo(deps: AppDeps, now: datetime) -> ResetReport:
    keys = await delete_private(deps.pool)
    for key in keys:
        await remove_key(deps, key)
    orphans = await sweep_orphans(deps, now)
    return ResetReport(deleted_products=len(keys), deleted_orphans=orphans)
