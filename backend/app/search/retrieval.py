from dataclasses import dataclass
from uuid import UUID

from app.catalog.repo_read import Executor
from app.search.filters import merged, without_soft
from app.search.hybrid import (
    CANDIDATES_PER_LEG,
    IMAGE_ONLY_MIN_SIMILARITY,
    MIN_RESULTS_BEFORE_RELAX,
    RESULT_LIMIT,
    rrf_merge,
)
from app.search.repo import FILTER_COLUMNS, keyword_ids, vector_ids
from app.search.schemas import FilterPlan, SearchFilters


@dataclass(frozen=True)
class Legs:
    keyword_text: str | None
    embedding: list[float] | None
    apply_floor: bool


@dataclass(frozen=True)
class Retrieved:
    hits: list[tuple[UUID, float]]
    relaxed: list[str]


def soft_names(soft: SearchFilters) -> list[str]:
    names: list[str] = []
    for column in FILTER_COLUMNS:
        if getattr(soft, column) is not None:
            names.append(column)
    return names


async def run_legs(conn: Executor, legs: Legs, f: SearchFilters) -> list[tuple[UUID, float]]:
    rankings: list[list[UUID]] = []
    vector_hits: list[tuple[UUID, float]] = []
    if legs.keyword_text is not None:
        rankings.append(await keyword_ids(conn, legs.keyword_text, f, CANDIDATES_PER_LEG))
    if legs.embedding is not None:
        found = await vector_ids(conn, legs.embedding, f, CANDIDATES_PER_LEG)
        ids: list[UUID] = []
        for id, similarity in found:
            if not legs.apply_floor or similarity >= IMAGE_ONLY_MIN_SIMILARITY:
                vector_hits.append((id, similarity))
                ids.append(id)
        rankings.append(ids)
    if legs.keyword_text is None:
        return vector_hits[:RESULT_LIMIT]
    return rrf_merge(rankings)


async def retrieve(conn: Executor, legs: Legs, plan: FilterPlan) -> Retrieved:
    hits = await run_legs(conn, legs, merged(plan))
    names = soft_names(plan.soft)
    if names and len(hits) < MIN_RESULTS_BEFORE_RELAX:
        return Retrieved(await run_legs(conn, legs, without_soft(plan)), names)
    return Retrieved(hits, [])
