from uuid import UUID

from pydantic import BaseModel

from app.catalog.repo import delete_by_creator, list_image_keys
from app.core.deps import AppDeps
from app.core.errors import InvalidKey, StorageFailure
from app.core.logging import get_logger
from app.core.supabase_admin import SupabaseAdmin

CATALOG_PREFIX = "catalog/"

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


async def sweep_orphans(deps: AppDeps) -> int:
    kept = await list_image_keys(deps.pool)
    removed = 0
    for key in await deps.storage.list_keys(CATALOG_PREFIX):
        if key not in kept and await remove_key(deps, key):
            removed += 1
    return removed


async def reset_demo(deps: AppDeps, admin: SupabaseAdmin) -> ResetReport:
    settings = deps.settings
    keys = await delete_by_creator(deps.pool, UUID(settings.demo_user_id))
    for key in keys:
        await remove_key(deps, key)
    orphans = await sweep_orphans(deps)
    await admin.set_password(settings.demo_user_id, settings.demo_password)
    return ResetReport(deleted_products=len(keys), deleted_orphans=orphans)
