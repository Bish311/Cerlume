from dataclasses import dataclass
from time import perf_counter

from app.core.deps import AppDeps
from app.search.schemas import SearchConfig, SearchRequest
from app.search.service import search
from eval.schemas import SLICE_IMAGE, SLICE_NO_ANSWER, QueryResult, QueryRow
from eval.tracing import traced

MS_PER_S = 1000
SESSION_PREFIX = "eval:"
TRACE_PREFIX = "eval-"
WARMUP_TEXT = "warm up lamp"
WARMUP_SUFFIX = "warmup"


@dataclass(frozen=True)
class RunContext:
    deps: AppDeps
    config: SearchConfig
    use_cache: bool
    run_id: str


def trace_id_for(run_id: str, number: int | str) -> str:
    return f"{TRACE_PREFIX}{run_id}-{number}"


def is_image_only(row: QueryRow) -> bool:
    return row.slice == SLICE_IMAGE or (row.slice == SLICE_NO_ANSWER and row.image_id is not None)


def needs_image(row: QueryRow) -> bool:
    return row.image_id is not None


def build_search_request(
    row: QueryRow, config: SearchConfig, use_cache: bool, run_id: str, image: bytes | None
) -> SearchRequest:
    text = None if is_image_only(row) else row.query
    return SearchRequest(
        text=text,
        image=image,
        config=config,
        session_id=f"{SESSION_PREFIX}{run_id}",
        use_cache=use_cache,
    )


async def warm_up(context: RunContext) -> None:
    request = SearchRequest(
        text=WARMUP_TEXT,
        config=context.config,
        session_id=f"{SESSION_PREFIX}{context.run_id}",
        use_cache=False,
    )
    with traced(trace_id_for(context.run_id, WARMUP_SUFFIX)):
        await search(context.deps, request)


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
    scores: list[float] = []
    for hit in response.hits:
        ranked.append(str(hit.product.id))
        scores.append(hit.score)
    return QueryResult(
        query_id=row.id,
        slice=row.slice,
        trace_id=trace_id,
        ranked=ranked,
        scores=scores,
        image_only=is_image_only(row),
        relevant=row.relevant,
        latency_ms=latency_ms,
    )
