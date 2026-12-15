from uuid import UUID

from app.catalog.repo_read import Executor
from app.core.errors import InvalidSearchLimit
from app.search.repo_events import SearchEventRow, insert_search_event, scrub_search_text
from app.search.schemas import SearchFilters

__all__ = [
    "FILTER_COLUMNS",
    "SearchEventRow",
    "filter_clause",
    "insert_search_event",
    "keyword_ids",
    "scrub_search_text",
    "vector_ids",
]
FILTER_COLUMNS: tuple[str, ...] = ("category", "colour", "material", "style", "shape")
MATCH_ALL = "true"
INVALID_LIMIT_MESSAGE = "search limit must be positive"
KEYWORD_SQL = """
with parsed as (
  select replace(plainto_tsquery('english', $1)::text, '&', '|')::tsquery as q
)
select p.id from products p, parsed
where numnode(parsed.q) > 0 and p.search_tsv @@ parsed.q
  and p.visibility = 'public' and {where}
order by ts_rank(p.search_tsv, parsed.q) desc, p.id
limit ${limit}
"""
VECTOR_SQL = """
select id, 1 - (embedding <=> $1::vector) as similarity from products
where embedding is not null and visibility = 'public' and {where}
order by embedding <=> $1::vector, id
limit ${limit}
"""


def filter_clause(f: SearchFilters, first_param: int) -> tuple[str, list[object]]:
    parts: list[str] = []
    params: list[object] = []
    for column in FILTER_COLUMNS:
        value = getattr(f, column)
        if value is not None:
            params.append(value)
            parts.append(column + " = $" + str(first_param + len(params) - 1))
    if f.price_min_cents is not None:
        params.append(f.price_min_cents)
        parts.append("price_cents >= $" + str(first_param + len(params) - 1))
    if f.price_max_cents is not None:
        params.append(f.price_max_cents)
        parts.append("price_cents <= $" + str(first_param + len(params) - 1))
    if f.in_stock is True:
        parts.append("inventory_count > 0")
    if not parts:
        return MATCH_ALL, params
    return " and ".join(parts), params


def check_limit(limit: int) -> None:
    if limit <= 0:
        raise InvalidSearchLimit(INVALID_LIMIT_MESSAGE)


async def keyword_ids(conn: Executor, text: str, f: SearchFilters, limit: int) -> list[UUID]:
    check_limit(limit)
    where, params = filter_clause(f, 2)
    sql = KEYWORD_SQL.format(where=where, limit=len(params) + 2)
    ids: list[UUID] = []
    for record in await conn.fetch(sql, text, *params, limit):
        ids.append(record["id"])
    return ids


async def vector_ids(
    conn: Executor, embedding: list[float], f: SearchFilters, limit: int
) -> list[tuple[UUID, float]]:
    check_limit(limit)
    where, params = filter_clause(f, 2)
    sql = VECTOR_SQL.format(where=where, limit=len(params) + 2)
    hits: list[tuple[UUID, float]] = []
    for record in await conn.fetch(sql, embedding, *params, limit):
        hits.append((record["id"], record["similarity"]))
    return hits
