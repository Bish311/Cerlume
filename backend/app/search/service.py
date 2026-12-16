from time import perf_counter
from uuid import UUID, uuid4

import asyncpg

from app.catalog.repo_read import get_products_by_ids
from app.core.auth import AuthUser
from app.core.decode import decode_in_thread
from app.core.deps import AppDeps
from app.core.logging import get_logger, trace_id_var
from app.core.shield import shielded
from app.ingestion.images import compress_preview
from app.search.filters import merged, plan_filters
from app.search.query_embed import Resolved, resolve_query
from app.search.repo import SearchEventRow, insert_search_event
from app.search.retrieval import Legs, Retrieved, retrieve
from app.search.schemas import Origin, SearchFilters, SearchHit, SearchRequest, SearchResponse

MS_PER_S = 1000
EVENT_ERRORS = (asyncpg.PostgresError, asyncpg.InterfaceError, OSError, TimeoutError)

logger = get_logger(__name__)


def build_legs(req: SearchRequest, resolved: Resolved) -> Legs:
    parsed = resolved.parsed
    text = parsed.text if parsed is not None else req.text
    return Legs(
        keyword_text=None if req.config == "vector_only" else text,
        embedding=resolved.embedding,
        apply_floor=req.text is None,
    )


async def to_hits(deps: AppDeps, found: Retrieved, viewer: AuthUser | None) -> list[SearchHit]:
    scores: dict[UUID, float] = {}
    for id, score in found.hits:
        scores[id] = score
    viewer_id = viewer.id if viewer is not None else None
    products = await get_products_by_ids(deps.pool, list(scores), viewer_id)
    hits: list[SearchHit] = []
    for product in products:
        hits.append(SearchHit(product=product, score=scores[product.id]))
    return hits


async def record_event(
    deps: AppDeps, req: SearchRequest, response: SearchResponse, started: float, origin: Origin
) -> None:
    ids: list[UUID] = []
    for hit in response.hits:
        ids.append(hit.product.id)
    row = SearchEventRow(
        trace_id=response.trace_id,
        session_id=req.session_id,
        query_text=req.text,
        has_image=req.image is not None,
        parsed_filters=response.parsed,
        config=req.config,
        result_ids=ids,
        latency_ms=int((perf_counter() - started) * MS_PER_S),
        result_count=len(ids),
        origin=origin,
    )
    try:
        await shielded(insert_search_event(deps.pool, row))
    except EVENT_ERRORS as error:
        logger.warning("search event insert failed: %s", error)


async def execute(
    deps: AppDeps, req: SearchRequest, viewer: AuthUser | None, origin: Origin
) -> SearchResponse:
    started = perf_counter()
    preview = None
    if req.image is not None:
        preview = await decode_in_thread(compress_preview, req.image)
    resolved = await resolve_query(deps, req, preview)
    plan = plan_filters(req.filters, resolved.parsed, req.cleared)
    found = await retrieve(deps.pool, build_legs(req, resolved), plan)
    applied: SearchFilters = merged(plan)
    response = SearchResponse(
        hits=await to_hits(deps, found, viewer),
        parsed=applied,
        relaxed=found.relaxed,
        trace_id=trace_id_var.get(),
    )
    logger.info("search done: cache_hit=%s hits=%d", resolved.cache_hit, len(response.hits))
    await record_event(deps, req, response, started, origin)
    return response


async def search(
    deps: AppDeps,
    req: SearchRequest,
    viewer: AuthUser | None = None,
    origin: Origin = "shopper",
) -> SearchResponse:
    if trace_id_var.get():
        return await execute(deps, req, viewer, origin)
    token = trace_id_var.set(uuid4().hex)
    try:
        return await execute(deps, req, viewer, origin)
    finally:
        trace_id_var.reset(token)
