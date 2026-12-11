from collections.abc import AsyncIterator
from uuid import UUID

from app.catalog.repo import (
    count_by_creator,
    get_product,
    update_price_stock,
)
from app.catalog.repo import delete_product as delete_row
from app.catalog.schemas import Product, ProductPatch, ProductSource
from app.core.auth import AuthUser
from app.core.deps import AppDeps
from app.core.errors import DemoLimitReached, Forbidden
from app.core.logging import get_logger
from app.core.sse import sse_event
from app.ingestion.schemas import IngestInput
from app.ingestion.service import ingest_events

DEMO_PRODUCT_CAP = 20
FOREIGN_MESSAGE = "demo accounts can only change their own products"
CAP_MESSAGE = f"demo accounts can create at most {DEMO_PRODUCT_CAP} products"
FALLBACK_SOURCE: ProductSource = "upload"
TEXT_KNOWN_FIELDS = ("details", "description")

logger = get_logger(__name__)


def ensure_can_modify(user: AuthUser, product: Product) -> None:
    if user.role == "demo" and product.created_by != user.id:
        raise Forbidden(FOREIGN_MESSAGE)


async def ensure_demo_capacity(deps: AppDeps, user: AuthUser) -> None:
    if user.role == "demo" and await count_by_creator(deps.pool, user.id) >= DEMO_PRODUCT_CAP:
        raise DemoLimitReached(CAP_MESSAGE)


async def delete_product(deps: AppDeps, user: AuthUser, id: UUID) -> None:
    ensure_can_modify(user, await get_product(deps.pool, id))
    key = await delete_row(deps.pool, id)
    try:
        await deps.storage.delete(key)
    except Exception:
        logger.exception("stored image %s left for the orphan sweep", key)


def edit_input(product: Product, patch: ProductPatch) -> IngestInput:
    known: dict[str, str] = {}
    for name in TEXT_KNOWN_FIELDS:
        value: str | None = getattr(patch, name)
        if value is not None:
            known[name] = value
    return IngestInput(
        title=patch.title or product.title,
        brand=product.brand if patch.brand is None else patch.brand,
        price_cents=patch.price_cents if patch.price_cents is not None else product.price_cents,
        inventory_count=(
            patch.inventory_count if patch.inventory_count is not None else product.inventory_count
        ),
        source=product.source or FALLBACK_SOURCE,
        known=known,
        product_id=product.id,
    )


def has_text_change(patch: ProductPatch) -> bool:
    for value in (patch.title, patch.brand, patch.details, patch.description):
        if value is not None:
            return True
    return False


async def done_event(id: UUID) -> AsyncIterator[str]:
    yield sse_event("done", {"product_id": str(id)})


async def patch_events(
    deps: AppDeps, user: AuthUser, id: UUID, patch: ProductPatch
) -> AsyncIterator[str]:
    product = await get_product(deps.pool, id)
    ensure_can_modify(user, product)
    await update_price_stock(deps.pool, id, patch.price_cents, patch.inventory_count)
    if has_text_change(patch):
        return ingest_events(deps, edit_input(product, patch), "edit_text")
    return done_event(id)
