from app.catalog.repo import find_id_by_sha
from app.core.decode import decode_in_thread
from app.core.errors import DuplicateImage, InvalidProductData
from app.ingestion.images import compress_image, sha256_hex, validate_upload
from app.ingestion.nodes_shared import NodeUpdate, current_deps, emit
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
    await decode_in_thread(validate_upload, image, content_type)
    emit("validate", "done")
    return NodeUpdate()


async def compress(state: IngestState) -> NodeUpdate:
    emit("compress", "running")
    compressed = await decode_in_thread(compress_image, require_image(state.data))
    emit("compress", "done")
    return {"full_webp": compressed.full_webp, "preview_webp": compressed.preview_webp}


async def dedupe(state: IngestState) -> NodeUpdate:
    emit("dedupe", "running")
    sha = sha256_hex(require_image(state.data))
    if await find_id_by_sha(current_deps().pool, sha, state.data.created_by) is not None:
        raise DuplicateImage(DUPLICATE_MESSAGE)
    emit("dedupe", "done")
    return {"sha": sha}
