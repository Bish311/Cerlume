import asyncio
from dataclasses import dataclass
from uuid import UUID

from app.catalog.repo_read import Executor
from app.search.filters import drop_soft, merged
from app.search.hybrid import (
    CANDIDATES_PER_LEG,
    IMAGE_ONLY_MIN_SIMILARITY,
    MIN_RESULTS_BEFORE_RELAX,
    RELAX_ORDER,
    RESULT_LIMIT,
    rrf_merge,
)
from app.search.repo import keyword_ids, vector_ids
from app.search.schemas import FilterPlan, SearchFilters, SoftField


@dataclass(frozen=True)
class Legs:
    keyword_text: str | None
    embedding: list[float] | None
    apply_floor: bool


@dataclass(frozen=True)
class Retrieved:
    hits: list[tuple[UUID, float]]
    relaxed: list[SoftField]


async def keyword_leg(conn: Executor, legs: Legs, f: SearchFilters) -> list[UUID]:
    if legs.keyword_text is None:
        return []
    return await keyword_ids(conn, legs.keyword_text, f, CANDIDATES_PER_LEG)


async def vector_leg(conn: Executor, legs: Legs, f: SearchFilters) -> list[tuple[UUID, float]]:
    if legs.embedding is None:
        return []
    found = await vector_ids(conn, legs.embedding, f, CANDIDATES_PER_LEG)
    kept: list[tuple[UUID, float]] = []
    for id, similarity in found:
        if not legs.apply_floor or similarity >= IMAGE_ONLY_MIN_SIMILARITY:
            kept.append((id, similarity))
    return kept


async def run_legs(conn: Executor, legs: Legs, f: SearchFilters) -> list[tuple[UUID, float]]:
    keyword, vector = await asyncio.gather(keyword_leg(conn, legs, f), vector_leg(conn, legs, f))
    if legs.keyword_text is None:
        return vector[:RESULT_LIMIT]
    vector_ranking: list[UUID] = []
    for id, _ in vector:
        vector_ranking.append(id)
    return rrf_merge([keyword, vector_ranking])


async def retrieve(conn: Executor, legs: Legs, plan: FilterPlan) -> Retrieved:
    hits = await run_legs(conn, legs, merged(plan))
    relaxed: list[SoftField] = []
    for field in RELAX_ORDER:
        if len(hits) >= MIN_RESULTS_BEFORE_RELAX:
            break
        if getattr(plan.soft, field) is None:
            continue
        plan = drop_soft(plan, field)
        relaxed.append(field)
        hits = await run_legs(conn, legs, merged(plan))
    return Retrieved(hits, relaxed)
