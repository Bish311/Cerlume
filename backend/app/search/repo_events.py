from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.catalog.repo_read import Executor
from app.search.schemas import (
    MAX_QUERY_CHARS,
    MAX_SESSION_ID_CHARS,
    Origin,
    SearchConfig,
    SearchFilters,
)

MAX_TRACE_ID_CHARS = 128
INSERT_SEARCH_EVENT_SQL = """
insert into search_events
  (trace_id, session_id, query_text, has_image, parsed_filters, config,
   result_ids, latency_ms, result_count, origin)
values ($1, $2, $3, $4, $5::jsonb, $6, $7, $8, $9, $10)
"""
SCRUB_SEARCH_TEXT_SQL = """
update search_events set query_text = null, session_id = null
where created_at < $1 and trace_id not like 'eval-%'
  and (query_text is not null or session_id is not null)
"""


class SearchEventRow(BaseModel):
    trace_id: str = Field(max_length=MAX_TRACE_ID_CHARS)
    session_id: str | None = Field(default=None, max_length=MAX_SESSION_ID_CHARS)
    query_text: str | None = Field(default=None, max_length=MAX_QUERY_CHARS)
    has_image: bool = False
    parsed_filters: SearchFilters | None = None
    config: SearchConfig | None = None
    result_ids: list[UUID] = []
    latency_ms: int | None = Field(default=None, ge=0)
    result_count: int | None = Field(default=None, ge=0)
    origin: Origin = "shopper"


async def insert_search_event(conn: Executor, row: SearchEventRow) -> None:
    filters_json = None
    if row.parsed_filters is not None:
        filters_json = row.parsed_filters.model_dump_json(exclude_none=True)
    await conn.execute(
        INSERT_SEARCH_EVENT_SQL,
        row.trace_id,
        row.session_id,
        row.query_text,
        row.has_image,
        filters_json,
        row.config,
        row.result_ids,
        row.latency_ms,
        row.result_count,
        row.origin,
    )


async def scrub_search_text(conn: Executor, before: datetime) -> int:
    status = await conn.execute(SCRUB_SEARCH_TEXT_SQL, before)
    return int(status.split()[-1])
