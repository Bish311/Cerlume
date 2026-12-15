from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any

import asyncpg
from pydantic import BaseModel

from app.analytics.repo import ANALYTICS_DAYS, TOP_QUERIES
from app.analytics.schemas import AnalyticsSummary
from app.analytics.service import get_summary
from app.core.config import Settings
from tests.api_support import Api, admin_headers, api_client, demo_headers
from tests.fakes import FakeLlm

INDEX_SQL = "select indexname from pg_indexes where indexname like '%_created_at_idx'"
OK_STATUS = 200
UNAUTHORIZED = 401
FORBIDDEN = 403
SUMMARY_PATH = "/api/analytics/summary"
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
DAY_ONE = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
DAY_TWO = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
TOO_OLD = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
OLDEST_DAY_START = datetime(2026, 11, 29, 6, 0, tzinfo=UTC)
JUST_BEFORE_WINDOW = datetime(2026, 11, 28, 23, 59, tzinfo=UTC)
LATENCIES = (10, 20, 30, 40)
RESULT_COUNTS = (0, 5, 5, 5)
DAY_ONE_EVENTS = 2
REAL_LATENCY_MS = 10
P50_MS = 25
P95_MS = 38
ZERO_RATE = 0.25
INSERT_EVENT_SQL = (
    "insert into search_events (created_at, trace_id, query_text, latency_ms, result_count) "
    "values ($1, $2, $3, $4, $5)"
)
INSERT_CALL_SQL = (
    "insert into llm_calls (created_at, trace_id, task, model, cost_microusd, ok) "
    "values ($1, $2, $3, 'bish1-model', $4, true)"
)


def pairs(items: Sequence[BaseModel], *fields: str) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for item in items:
        values: list[Any] = []
        for field in fields:
            values.append(getattr(item, field))
        rows.append(tuple(values))
    return rows


async def seed_events(pool: asyncpg.Pool) -> None:
    for index, latency in enumerate(LATENCIES):
        query = "bish1 teak bench" if index == 0 else f"bish1 query {index}"
        stamp = DAY_ONE if index < DAY_ONE_EVENTS else DAY_TWO
        await pool.execute(
            INSERT_EVENT_SQL, stamp, f"trace-{index}", query, latency, RESULT_COUNTS[index]
        )
    await pool.execute(INSERT_EVENT_SQL, TOO_OLD, "trace-old", "bish1 old", 999, 0)


async def seed_assistant_event(pool: asyncpg.Pool) -> None:
    await pool.execute(
        "insert into search_events (created_at, trace_id, query_text, latency_ms, "
        "result_count, origin) values ($1, 'trace-bot', 'bish1 bot query', 900, 0, 'assistant')",
        DAY_ONE,
    )


async def seed_calls(pool: asyncpg.Pool) -> None:
    await pool.execute(INSERT_CALL_SQL, DAY_ONE, "trace-0", "query_parse", 100)
    await pool.execute(INSERT_CALL_SQL, DAY_ONE, "trace-1", "query_parse", 50)
    await pool.execute(INSERT_CALL_SQL, DAY_ONE, "trace-2", "enrich", 700)
    await pool.execute(INSERT_CALL_SQL, DAY_TWO, "trace-3", "enrich", 20)
    await pool.execute(INSERT_CALL_SQL, TOO_OLD, "trace-old", "enrich", 5000)


async def test_zero_result_rate_is_one_quarter(pool: asyncpg.Pool) -> None:
    await seed_events(pool)
    summary = await get_summary(pool, now=NOW)
    assert summary.zero_result_rate == ZERO_RATE


async def test_assistant_searches_are_excluded_from_analytics(pool: asyncpg.Pool) -> None:
    await seed_events(pool)
    await seed_assistant_event(pool)
    summary = await get_summary(pool, now=NOW)
    assert summary.zero_result_rate == ZERO_RATE
    assert summary.latency_p95_ms == P95_MS
    assert pairs(summary.searches_per_day, "day", "count") == [
        (date(2026, 12, 10), 2),
        (date(2026, 12, 11), 2),
    ]
    assert pairs(summary.top_zero_result_queries, "query_text", "count") == [
        ("bish1 teak bench", 1)
    ]


async def test_latency_percentiles(pool: asyncpg.Pool) -> None:
    await seed_events(pool)
    summary = await get_summary(pool, now=NOW)
    assert summary.latency_p50_ms == P50_MS
    assert summary.latency_p95_ms == P95_MS


async def test_searches_per_day_and_window(pool: asyncpg.Pool) -> None:
    await seed_events(pool)
    summary = await get_summary(pool, now=NOW)
    assert pairs(summary.searches_per_day, "day", "count") == [
        (date(2026, 12, 10), 2),
        (date(2026, 12, 11), 2),
    ]


async def test_cost_per_day_is_grouped_by_task(pool: asyncpg.Pool) -> None:
    await seed_calls(pool)
    summary = await get_summary(pool, now=NOW)
    assert pairs(summary.cost_per_day, "day", "task", "cost_microusd") == [
        (date(2026, 12, 10), "enrich", 700),
        (date(2026, 12, 10), "query_parse", 150),
        (date(2026, 12, 11), "enrich", 20),
    ]


async def test_top_zero_result_queries(pool: asyncpg.Pool) -> None:
    await seed_events(pool)
    summary = await get_summary(pool, days=ANALYTICS_DAYS, now=NOW)
    assert pairs(summary.top_zero_result_queries, "query_text", "count") == [
        ("bish1 teak bench", 1)
    ]
    assert len(summary.top_zero_result_queries) <= TOP_QUERIES


async def test_empty_tables_give_zeroes(pool: asyncpg.Pool) -> None:
    summary = await get_summary(pool, now=NOW)
    assert summary == AnalyticsSummary(
        searches_per_day=[],
        zero_result_rate=0.0,
        latency_p50_ms=0,
        latency_p95_ms=0,
        cost_per_day=[],
        top_zero_result_queries=[],
    )


async def test_summary_route_needs_token(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(SUMMARY_PATH)
    assert response.status_code == UNAUTHORIZED


async def read_summary(api: Api, headers: dict[str, str]) -> int:
    response = await api.client.get(SUMMARY_PATH, headers=headers)
    return response.status_code


async def test_analytics_ok_for_admin(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        assert await read_summary(api, admin_headers()) == OK_STATUS


async def test_analytics_forbidden_for_demo(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        assert await read_summary(api, demo_headers()) == FORBIDDEN


async def test_analytics_forbidden_code(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(SUMMARY_PATH, headers=demo_headers())
    assert response.status_code == FORBIDDEN
    assert response.json()["error"] == "forbidden"


async def test_window_is_whole_utc_days(pool: asyncpg.Pool) -> None:
    await pool.execute(INSERT_EVENT_SQL, OLDEST_DAY_START, "trace-in", "bish1 in", 10, 1)
    await pool.execute(INSERT_EVENT_SQL, JUST_BEFORE_WINDOW, "trace-out", "bish1 out", 10, 1)
    await pool.execute(INSERT_CALL_SQL, OLDEST_DAY_START, "trace-in", "enrich", 10)
    await pool.execute(INSERT_CALL_SQL, JUST_BEFORE_WINDOW, "trace-out", "enrich", 10)
    summary = await get_summary(pool, now=NOW)
    assert pairs(summary.searches_per_day, "day", "count") == [(date(2026, 11, 29), 1)]
    assert pairs(summary.cost_per_day, "day", "cost_microusd") == [(date(2026, 11, 29), 10)]


async def test_eval_traffic_is_excluded(pool: asyncpg.Pool) -> None:
    await pool.execute(INSERT_EVENT_SQL, DAY_ONE, "eval-run-1", "bish1 eval", 900, 0)
    await pool.execute(INSERT_CALL_SQL, DAY_ONE, "eval-run-1", "enrich", 9000)
    await pool.execute(INSERT_EVENT_SQL, DAY_ONE, "trace-real", "bish1 real", 10, 3)
    await pool.execute(INSERT_CALL_SQL, DAY_ONE, "trace-real", "enrich", 5)
    summary = await get_summary(pool, now=NOW)
    assert pairs(summary.searches_per_day, "day", "count") == [(date(2026, 12, 10), 1)]
    assert pairs(summary.cost_per_day, "day", "cost_microusd") == [(date(2026, 12, 10), 5)]
    assert summary.zero_result_rate == 0.0
    assert summary.latency_p95_ms == REAL_LATENCY_MS
    assert summary.top_zero_result_queries == []


async def test_log_tables_have_time_indexes(pool: asyncpg.Pool) -> None:
    names = await pool.fetch(INDEX_SQL)
    found: list[str] = []
    for record in names:
        found.append(record["indexname"])
    assert sorted(found) == [
        "llm_calls_created_at_idx",
        "products_visibility_created_at_idx",
        "search_events_created_at_idx",
    ]
