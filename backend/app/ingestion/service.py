from collections.abc import AsyncGenerator
from contextlib import aclosing

from app.core.deps import AppDeps
from app.core.sse import sse_event
from app.ingestion.graph import run_ingest
from app.ingestion.schemas import IngestInput, IngestMode, StepEvent


async def ingest_events(deps: AppDeps, data: IngestInput, mode: IngestMode) -> AsyncGenerator[str]:
    async with aclosing(run_ingest(deps, data, mode)) as items:
        async for item in items:
            if isinstance(item, StepEvent):
                yield sse_event("step", item)
            else:
                yield sse_event("done", {"product_id": str(item)})
