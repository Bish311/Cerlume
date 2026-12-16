from collections.abc import AsyncGenerator
from contextlib import aclosing
from uuid import UUID

from app.catalog.repo import find_id_by_sha
from app.core.deps import AppDeps
from app.core.errors import DuplicateImage
from app.core.sse import sse_event
from app.ingestion.graph import run_ingest
from app.ingestion.images import sha256_hex
from app.ingestion.nodes import DUPLICATE_MESSAGE
from app.ingestion.schemas import IngestInput, IngestMode, StepEvent


async def ensure_new_image(deps: AppDeps, image: bytes, owner: UUID) -> None:
    if await find_id_by_sha(deps.pool, sha256_hex(image), owner) is not None:
        raise DuplicateImage(DUPLICATE_MESSAGE)


async def ingest_events(deps: AppDeps, data: IngestInput, mode: IngestMode) -> AsyncGenerator[str]:
    async with aclosing(run_ingest(deps, data, mode)) as items:
        async for item in items:
            if isinstance(item, StepEvent):
                yield sse_event("step", item)
            else:
                yield sse_event("done", {"product_id": str(item)})
