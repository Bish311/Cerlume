from uuid import UUID

from pydantic import BaseModel

from app.catalog.repo import delete_by_creator, list_image_keys
from app.core.deps import AppDeps
from app.core.errors import InvalidDemoUser, InvalidKey, StorageFailure
from app.core.logging import get_logger
from app.core.supabase_admin import SupabaseAdmin
from app.ingestion.nodes_finish import IMAGE_PREFIX

INVALID_DEMO_USER = "DEMO_USER_ID is not a valid user id"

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
    listed = await deps.storage.list_keys(IMAGE_PREFIX)
    kept = await list_image_keys(deps.pool)
    removed = 0
    for key in listed:
        if key not in kept and await remove_key(deps, key):
            removed += 1
    return removed


def demo_user_uuid(raw: str) -> UUID:
    try:
        return UUID(raw)
    except ValueError as error:
        raise InvalidDemoUser(INVALID_DEMO_USER) from error


async def reset_demo(deps: AppDeps, admin: SupabaseAdmin) -> ResetReport:
    settings = deps.settings
    keys = await delete_by_creator(deps.pool, demo_user_uuid(settings.demo_user_id))
    for key in keys:
        await remove_key(deps, key)
    orphans = await sweep_orphans(deps)
    await admin.set_password(settings.demo_user_id, settings.demo_password)
    return ResetReport(deleted_products=len(keys), deleted_orphans=orphans)
