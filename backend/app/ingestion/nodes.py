import asyncio

from app.catalog.repo import find_id_by_sha
from app.core.deps import AppDeps
from app.core.errors import DuplicateImage, InvalidProductData
from app.ingestion.images import compress_image, sha256_hex, validate_upload
from app.ingestion.nodes_shared import NodeUpdate, emit
from app.ingestion.schemas import IngestInput, IngestState

IMAGE_REQUIRED_MESSAGE = "an image is required to create a product"
DUPLICATE_MESSAGE = "an identical image is already in the catalogue"


def require_image(data: IngestInput) -> bytes:
    if data.image is None or data.content_type is None:
        raise InvalidProductData(IMAGE_REQUIRED_MESSAGE)
    return data.image


async def validate(state: IngestState) -> NodeUpdate:
    emit("validate", "running")
    image = require_image(state.data)
    content_type = state.data.content_type or ""
    await asyncio.to_thread(validate_upload, image, content_type)
    emit("validate", "done")
    return {}


async def compress(state: IngestState) -> NodeUpdate:
    emit("compress", "running")
    compressed = await asyncio.to_thread(compress_image, require_image(state.data))
    emit("compress", "done")
    return {"full_webp": compressed.full_webp, "preview_webp": compressed.preview_webp}


async def dedupe(deps: AppDeps, state: IngestState) -> NodeUpdate:
    emit("dedupe", "running")
    sha = sha256_hex(require_image(state.data))
    if await find_id_by_sha(deps.pool, sha) is not None:
        raise DuplicateImage(DUPLICATE_MESSAGE)
    emit("dedupe", "done")
    return {"sha": sha}
