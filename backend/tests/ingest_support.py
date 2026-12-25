import asyncio
import io
import time
from uuid import UUID

import asyncpg
from PIL import Image
from pydantic import BaseModel

from app.core.cache import QueryCache, create_redis
from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.errors import CerlumeError, LlmUnavailable
from app.core.llm_types import JsonRequest
from app.core.logging import trace_id_var
from app.core.ratelimit import RateLimiter
from app.core.storage_local import LocalDiskStorage
from app.ingestion.graph import run_ingest
from app.ingestion.schemas import Enrichment, IngestInput, IngestMode, StepEvent
from tests.fakes import FakeLlm

ENRICH_TASK = "enrich"
CACHE_TTL_S = 60
IMAGE_SIZE = (96, 64)
Scripted = dict[str, list[BaseModel | CerlumeError]]
STEP_ORDER = ("validate", "compress", "dedupe", "enrich", "embed", "upsert")
EDIT_SKIPPED = ("validate", "compress", "dedupe", "enrich")


class RecordingLlm(FakeLlm):
    def __init__(self, json_responses: Scripted | None = None) -> None:
        super().__init__(json_responses)
        self.schemas: list[dict[str, object] | None] = []
        self.trace_ids: list[str] = []

    async def complete_json[T: BaseModel](self, req: JsonRequest[T]) -> T:
        self.schemas.append(req.json_schema)
        self.trace_ids.append(trace_id_var.get())
        return await super().complete_json(req)


class EmbedDownLlm(FakeLlm):
    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        self.calls.append("embed")
        raise LlmUnavailable("embedding backend down")


class SlowEmbedLlm(FakeLlm):
    def __init__(self, json_responses: Scripted | None = None) -> None:
        super().__init__(json_responses)
        self.started = asyncio.Event()
        self.cancelled = False

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        self.calls.append("embed")
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        return await super().embed(text, image_webp)


def encode_png(size: tuple[int, int], colour: tuple[int, int, int] = (200, 30, 30)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, format="PNG")
    return buffer.getvalue()


def make_image(colour: tuple[int, int, int]) -> bytes:
    return encode_png(IMAGE_SIZE, colour)


def enrichment(**overrides: object) -> Enrichment:
    base = Enrichment(
        is_product=True,
        is_safe=True,
        category="side-table",
        colour="brown",
        material="wood",
        style="modern",
        shape="round",
        details="Four tapered legs",
        description="A small walnut side table",
    )
    return base.model_copy(update=overrides)


def ingest_input(image: bytes | None, **overrides: object) -> IngestInput:
    base = IngestInput(
        image=image,
        content_type="image/png" if image is not None else None,
        title="Bish1 Walnut Side Table",
        brand="Bishwayan2 Works",
        price_cents=12900,
        inventory_count=3,
        source="upload",
        visibility="public",
    )
    return base.model_copy(update=overrides)


def build_deps(settings: Settings, pool: asyncpg.Pool, llm: FakeLlm) -> AppDeps:
    client = create_redis("")
    return AppDeps(
        pool=pool,
        llm=llm,
        storage=LocalDiskStorage(settings.local_storage_dir, settings.public_image_base_url),
        settings=settings,
        limiter=RateLimiter(client, time.time),
        cache=QueryCache(client, CACHE_TTL_S),
    )


async def collect(
    deps: AppDeps, data: IngestInput, mode: IngestMode = "create"
) -> list[StepEvent | UUID]:
    items: list[StepEvent | UUID] = []
    async for item in run_ingest(deps, data, mode):
        items.append(item)
    return items


def events_of(items: list[StepEvent | UUID]) -> list[StepEvent]:
    events: list[StepEvent] = []
    for item in items:
        if isinstance(item, StepEvent):
            events.append(item)
    return events


def enrich_script(*outcomes: BaseModel | CerlumeError) -> Scripted:
    queue: list[BaseModel | CerlumeError] = list(outcomes)
    return {ENRICH_TASK: queue}
