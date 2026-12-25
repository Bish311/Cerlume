from uuid import UUID

from app.catalog.repo import get_image_key, get_product, insert_product, update_text
from app.catalog.schemas import NewProduct, TextUpdate
from app.core.deps import AppDeps
from app.core.errors import InvalidProductData
from app.core.storage_key import IMAGE_SUFFIX
from app.ingestion.embed_text import build_embed_text
from app.ingestion.nodes_shared import NodeUpdate, current_deps, emit
from app.ingestion.schemas import Attributes, IngestInput, IngestState
from app.ingestion.store_image import store_image
from app.ingestion.vocab import OTHER

IMAGE_PREFIX = "catalog/"
SHARED_OWNER = "shared"
PRODUCT_ID_MESSAGE = "product_id is required to edit a product"


def require_product_id(data: IngestInput) -> UUID:
    if data.product_id is None:
        raise InvalidProductData(PRODUCT_ID_MESSAGE)
    return data.product_id


async def load_stored(
    deps: AppDeps, data: IngestInput
) -> tuple[str, str | None, Attributes, bytes]:
    product_id = require_product_id(data)
    product = await get_product(deps.pool, product_id)
    image = await deps.storage.get(await get_image_key(deps.pool, product_id))
    attributes = Attributes(
        category=product.category or OTHER,
        colour=product.colour or OTHER,
        material=product.material or OTHER,
        style=product.style or OTHER,
        shape=product.shape or OTHER,
        details=data.known.get("details", product.details or ""),
        description=data.known.get("description", product.description or ""),
    )
    title = data.known.get("title", product.title)
    brand = data.known.get("brand", product.brand)
    return title, brand, attributes, image


async def embed(state: IngestState) -> NodeUpdate:
    emit("embed", "running")
    deps = current_deps()
    title, brand = state.data.title, state.data.brand
    attributes, image = state.attributes, state.full_webp
    if state.mode == "edit_text":
        title, brand, attributes, image = await load_stored(deps, state.data)
    text = build_embed_text(title, brand, attributes)
    vector = await deps.llm.embed(text, image)
    emit("embed", "done")
    return {"attributes": attributes, "embedding": vector}


async def create_row(deps: AppDeps, state: IngestState) -> UUID:
    data, attributes = state.data, state.attributes
    owner = str(data.created_by) if data.created_by else SHARED_OWNER
    key = f"{IMAGE_PREFIX}{owner}/{state.sha}{IMAGE_SUFFIX}"
    url = await store_image(deps.storage, key, state.full_webp)
    product = NewProduct(
        source=data.source,
        source_id=data.source_id,
        title=data.title,
        brand=data.brand,
        price_cents=data.price_cents,
        inventory_count=data.inventory_count,
        image_key=key,
        image_url=url,
        image_sha256=state.sha,
        category=attributes.category,
        colour=attributes.colour,
        material=attributes.material,
        style=attributes.style,
        shape=attributes.shape,
        details=attributes.details,
        description=attributes.description,
        embedding=state.embedding,
        created_by=data.created_by,
        visibility=data.visibility,
    )
    return await insert_product(deps.pool, product)


async def edit_row(deps: AppDeps, state: IngestState) -> UUID:
    product_id = require_product_id(state.data)
    known = state.data.known
    update = TextUpdate(
        title=known.get("title"),
        brand=known.get("brand"),
        details=known.get("details"),
        description=known.get("description"),
        embedding=state.embedding,
    )
    await update_text(deps.pool, product_id, update)
    return product_id
