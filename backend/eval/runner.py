from dataclasses import dataclass
from time import perf_counter

from app.core.deps import AppDeps
from app.search.schemas import SearchConfig, SearchRequest
from app.search.service import search
from eval.schemas import IMAGE_SLICES, QueryResult, QueryRow
from eval.tracing import traced

MS_PER_S = 1000
SESSION_PREFIX = "eval:"
TRACE_PREFIX = "eval-"
TEXTLESS_SLICE = "image"


@dataclass(frozen=True)
class RunContext:
    deps: AppDeps
    config: SearchConfig
    use_cache: bool
    run_id: str


def trace_id_for(run_id: str, number: int) -> str:
    return f"{TRACE_PREFIX}{run_id}-{number}"


def build_search_request(
    row: QueryRow, config: SearchConfig, use_cache: bool, run_id: str, image: bytes | None
) -> SearchRequest:
    text = None if row.slice == TEXTLESS_SLICE else row.query
    return SearchRequest(
        text=text,
        image=image,
        config=config,
        session_id=f"{SESSION_PREFIX}{run_id}",
        use_cache=use_cache,
    )


def needs_image(row: QueryRow) -> bool:
    return row.slice in IMAGE_SLICES


async def run_search(
    context: RunContext, row: QueryRow, number: int, image: bytes | None
) -> QueryResult:
    request = build_search_request(row, context.config, context.use_cache, context.run_id, image)
    trace_id = trace_id_for(context.run_id, number)
    with traced(trace_id):
        started = perf_counter()
        response = await search(context.deps, request)
        latency_ms = (perf_counter() - started) * MS_PER_S
    ranked: list[str] = []
    for hit in response.hits:
        ranked.append(str(hit.product.id))
    return QueryResult(
        query_id=row.id,
        slice=row.slice,
        trace_id=trace_id,
        ranked=ranked,
        relevant=row.relevant,
        latency_ms=latency_ms,
    )
