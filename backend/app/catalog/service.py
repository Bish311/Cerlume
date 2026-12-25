from collections.abc import AsyncGenerator
from contextlib import aclosing
from uuid import UUID

from pydantic import ValidationError

from app.catalog.repo import (
    count_by_creator,
    get_product,
    update_price_stock,
)
from app.catalog.repo import delete_product as delete_row
from app.catalog.repo_read import NOT_FOUND_MESSAGE
from app.catalog.schemas import ProductPatch, ProductRow, ProductSource
from app.core.auth import AuthUser
from app.core.deps import AppDeps
from app.core.errors import (
    DemoLimitReached,
    Forbidden,
    InvalidKey,
    InvalidProductData,
    NotFound,
    StorageFailure,
)
from app.core.logging import get_logger
from app.core.sse import sse_event
from app.core.storage_key import card_name
from app.ingestion.graph import run_ingest
from app.ingestion.schemas import IngestInput, StepEvent

DEMO_PRODUCT_CAP = 20
FOREIGN_MESSAGE = "demo accounts can only change their own products"
CAP_MESSAGE = f"demo accounts can create at most {DEMO_PRODUCT_CAP} products"
FALLBACK_SOURCE: ProductSource = "upload"
TEXT_KNOWN_FIELDS = ("title", "brand", "details", "description")
INVALID_EDIT_MESSAGE = "stored product values are not valid for editing"

logger = get_logger(__name__)


def ensure_can_modify(user: AuthUser, row: ProductRow) -> None:
    if user.role == "admin" or row.created_by == user.id:
        return
    if row.visibility == "private":
        raise NotFound(NOT_FOUND_MESSAGE)
    raise Forbidden(FOREIGN_MESSAGE)


async def ensure_demo_capacity(deps: AppDeps, user: AuthUser) -> None:
    if user.role == "demo" and await count_by_creator(deps.pool, user.id) >= DEMO_PRODUCT_CAP:
        raise DemoLimitReached(CAP_MESSAGE)


async def delete_product(deps: AppDeps, user: AuthUser, id: UUID) -> None:
    ensure_can_modify(user, await get_product(deps.pool, id))
    key = await delete_row(deps.pool, id)
    for name in (key, card_name(key)):
        try:
            await deps.storage.delete(name)
        except (StorageFailure, InvalidKey):
            logger.exception("stored image %s left for the orphan sweep", name)


def edit_input(product: ProductRow, patch: ProductPatch) -> IngestInput:
    known: dict[str, str] = {}
    for name in TEXT_KNOWN_FIELDS:
        value: str | None = getattr(patch, name)
        if value is not None:
            known[name] = value
    try:
        return IngestInput(
            title=product.title,
            brand=product.brand,
            price_cents=product.price_cents,
            inventory_count=product.inventory_count,
            source=product.source or FALLBACK_SOURCE,
            visibility=product.visibility,
            known=known,
            product_id=product.id,
        )
    except ValidationError as error:
        raise InvalidProductData(INVALID_EDIT_MESSAGE) from error


def has_text_change(patch: ProductPatch) -> bool:
    for value in (patch.title, patch.brand, patch.details, patch.description):
        if value is not None:
            return True
    return False


async def edit_steps(deps: AppDeps, data: IngestInput) -> AsyncGenerator[str]:
    async with aclosing(run_ingest(deps, data, "edit_text")) as items:
        async for item in items:
            if isinstance(item, StepEvent):
                yield sse_event("step", item)


async def patch_stream(
    deps: AppDeps, id: UUID, patch: ProductPatch, data: IngestInput | None
) -> AsyncGenerator[str]:
    if data is not None:
        async with aclosing(edit_steps(deps, data)) as steps:
            async for chunk in steps:
                yield chunk
    if patch.price_cents is not None or patch.inventory_count is not None:
        await update_price_stock(deps.pool, id, patch.price_cents, patch.inventory_count)
    yield sse_event("done", {"product_id": str(id)})


async def patch_events(
    deps: AppDeps, user: AuthUser, id: UUID, patch: ProductPatch
) -> AsyncGenerator[str]:
    product = await get_product(deps.pool, id)
    ensure_can_modify(user, product)
    data = edit_input(product, patch) if has_text_change(patch) else None
    return patch_stream(deps, id, patch, data)
