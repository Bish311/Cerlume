from datetime import datetime

from app.analytics.schemas import AnalyticsSummary, DayCount, DayTaskCost, QueryCount
from app.catalog.repo_read import Executor

ANALYTICS_DAYS = 14
TOP_QUERIES = 10
P50 = 0.5
P95 = 0.95
WINDOW = """created_at >= (
  ((coalesce($2::timestamptz, now()) at time zone 'utc')::date - ($1::int - 1)) at time zone 'utc'
) and trace_id not like 'eval-%'"""
SEARCHES_PER_DAY_SQL = f"""
select (created_at at time zone 'utc')::date as day, count(*)::int as count
from search_events where {WINDOW} and origin = 'shopper' group by 1 order by 1
"""
TOTALS_SQL = f"""
select count(*)::int as total, count(*) filter (where result_count = 0)::int as zero,
  floor(coalesce(percentile_cont($3) within group (order by latency_ms), 0))::int as p50,
  floor(coalesce(percentile_cont($4) within group (order by latency_ms), 0))::int as p95
from search_events where {WINDOW} and origin = 'shopper'
"""
COST_PER_DAY_SQL = f"""
select (created_at at time zone 'utc')::date as day, task,
  coalesce(sum(cost_microusd), 0)::bigint as cost_microusd
from llm_calls where {WINDOW} group by 1, 2 order by 1, 2
"""
TOP_ZERO_QUERIES_SQL = f"""
select query_text, count(*)::int as count from search_events
where {WINDOW} and origin = 'shopper' and result_count = 0 and query_text is not null
group by query_text order by count desc, query_text limit $3
"""


async def read_totals(conn: Executor, days: int, now: datetime | None) -> tuple[float, int, int]:
    row = await conn.fetchrow(TOTALS_SQL, days, now, P50, P95)
    if row is None or row["total"] == 0:
        return 0.0, 0, 0
    return row["zero"] / row["total"], row["p50"], row["p95"]


async def get_summary(
    conn: Executor, days: int = ANALYTICS_DAYS, now: datetime | None = None
) -> AnalyticsSummary:
    searches: list[DayCount] = []
    for record in await conn.fetch(SEARCHES_PER_DAY_SQL, days, now):
        searches.append(DayCount(day=record["day"], count=record["count"]))
    costs: list[DayTaskCost] = []
    for record in await conn.fetch(COST_PER_DAY_SQL, days, now):
        costs.append(
            DayTaskCost(
                day=record["day"], task=record["task"], cost_microusd=record["cost_microusd"]
            )
        )
    queries: list[QueryCount] = []
    for record in await conn.fetch(TOP_ZERO_QUERIES_SQL, days, now, TOP_QUERIES):
        queries.append(QueryCount(query_text=record["query_text"], count=record["count"]))
    rate, p50, p95 = await read_totals(conn, days, now)
    return AnalyticsSummary(
        searches_per_day=searches,
        zero_result_rate=rate,
        latency_p50_ms=p50,
        latency_p95_ms=p95,
        cost_per_day=costs,
        top_zero_result_queries=queries,
    )
