from datetime import UTC, datetime, timedelta
from uuid import UUID

import asyncpg
import pytest

from app.core.errors import InvalidSearchLimit
from app.search.repo import (
    SearchEventRow,
    filter_clause,
    insert_search_event,
    keyword_ids,
    scrub_search_text,
    vector_ids,
)
from app.search.schemas import SearchFilters
from tests.db import EMBEDDING_DIM, insert_fixture_product

LIMIT = 10
FIRST_PARAM = 3
LOW_PRICE = 5000
MID_PRICE = 8000
HIGH_PRICE = 12000
SIMILARITY_TOLERANCE = 1e-6
EVENT_LATENCY_MS = 42
PRODUCT_COUNT = 3
EVENT_COUNT = 2
HOSTILE_TEXT = "Bish1's; drop table products"
SCALE = 3.0
INTERNAL_ERROR_STATUS = 500
LARGEST_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
MIDDLE_ID = UUID("00000000-0000-4000-8000-000000000002")
SMALLEST_ID = UUID("00000000-0000-4000-8000-000000000001")
PIN_ID_SQL = "update products set id = $1 where id = $2"
AGED_EVENT_SQL = """
insert into search_events (trace_id, session_id, query_text, created_at)
values ($1, 'session-bish1', 'old walnut table', $2)
"""
TEXT_SQL = "select query_text, session_id from search_events where trace_id = $1"
RETENTION = timedelta(days=30)


def one_hot(index: int) -> list[float]:
    vector = [0.0] * EMBEDDING_DIM
    vector[index] = 1.0
    return vector


def scaled(vector: list[float], factor: float) -> list[float]:
    scaled_vector: list[float] = []
    for value in vector:
        scaled_vector.append(value * factor)
    return scaled_vector


async def pin_id(pool: asyncpg.Pool, current: UUID, fixed: UUID) -> UUID:
    await pool.execute(PIN_ID_SQL, fixed, current)
    return fixed


def hit_ids(hits: list[tuple[UUID, float]]) -> list[UUID]:
    ids: list[UUID] = []
    for hit in hits:
        ids.append(hit[0])
    return ids


async def seed_lamps(pool: asyncpg.Pool) -> dict[str, UUID]:
    ids: dict[str, UUID] = {}
    ids["both"] = await insert_fixture_product(
        pool,
        title="Bish1 Oak Lamp",
        colour="brown",
        price_cents=LOW_PRICE,
        inventory_count=2,
        embedding=one_hot(0),
    )
    ids["both"] = await pin_id(pool, ids["both"], MIDDLE_ID)
    ids["lamp"] = await insert_fixture_product(
        pool,
        title="Bishwayan2 Brass Lamp",
        colour="black",
        price_cents=MID_PRICE,
        inventory_count=0,
        embedding=one_hot(1),
    )
    ids["lamp"] = await pin_id(pool, ids["lamp"], LARGEST_ID)
    ids["chair"] = await insert_fixture_product(
        pool,
        title="Bish3 Oak Chair",
        colour="black",
        price_cents=HIGH_PRICE,
        inventory_count=5,
        embedding=one_hot(2),
    )
    ids["chair"] = await pin_id(pool, ids["chair"], SMALLEST_ID)
    return ids


def test_filter_clause_single_column() -> None:
    clause = filter_clause(SearchFilters(colour="black"), FIRST_PARAM)
    assert clause == ("colour = $3", ["black"])


def test_filter_clause_empty_matches_all() -> None:
    assert filter_clause(SearchFilters(), FIRST_PARAM) == ("true", [])


def test_filter_clause_in_stock_only_when_true() -> None:
    assert filter_clause(SearchFilters(in_stock=True), 1) == ("inventory_count > 0", [])
    assert filter_clause(SearchFilters(in_stock=False), 1) == ("true", [])


def test_filter_clause_numbers_params_in_order() -> None:
    f = SearchFilters(colour="black", price_min_cents=LOW_PRICE, price_max_cents=HIGH_PRICE)
    clause = filter_clause(f, FIRST_PARAM)
    assert clause == (
        "colour = $3 and price_cents >= $4 and price_cents <= $5",
        ["black", LOW_PRICE, HIGH_PRICE],
    )


async def test_keyword_or_semantics_and_ranking(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    found = await keyword_ids(pool, "oak lamp", SearchFilters(), LIMIT)
    assert found[0] == ids["both"]
    assert ids["lamp"] in found


async def seed_twins(pool: asyncpg.Pool) -> None:
    for fixed in (MIDDLE_ID, SMALLEST_ID):
        created = await insert_fixture_product(pool, title="Bish5 Cane Stool", embedding=one_hot(3))
        await pin_id(pool, created, fixed)


async def test_keyword_ties_break_by_ascending_id(pool: asyncpg.Pool) -> None:
    await seed_twins(pool)
    found = await keyword_ids(pool, "cane stool", SearchFilters(), LIMIT)
    assert found == [SMALLEST_ID, MIDDLE_ID]


async def test_vector_ties_break_by_ascending_id(pool: asyncpg.Pool) -> None:
    await seed_twins(pool)
    hits = await vector_ids(pool, one_hot(3), SearchFilters(), LIMIT)
    assert hit_ids(hits) == [SMALLEST_ID, MIDDLE_ID]


@pytest.mark.parametrize("text", ["the", "???", ""])
async def test_keyword_empty_query_returns_nothing(pool: asyncpg.Pool, text: str) -> None:
    await seed_lamps(pool)
    assert await keyword_ids(pool, text, SearchFilters(), LIMIT) == []


async def test_keyword_hostile_text_is_safe(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    found = await keyword_ids(pool, HOSTILE_TEXT, SearchFilters(), LIMIT)
    assert ids["both"] in found
    assert await pool.fetchval("select count(*) from products") == PRODUCT_COUNT


async def test_keyword_colour_filter(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    found = await keyword_ids(pool, "oak lamp", SearchFilters(colour="black"), LIMIT)
    assert ids["both"] not in found
    assert ids["lamp"] in found


async def test_keyword_in_stock_true_excludes_empty_stock(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    found = await keyword_ids(pool, "lamp", SearchFilters(in_stock=True), LIMIT)
    assert found == [ids["both"]]


async def test_keyword_in_stock_false_keeps_empty_stock(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    found = await keyword_ids(pool, "lamp", SearchFilters(in_stock=False), LIMIT)
    assert ids["lamp"] in found
    assert ids["both"] in found


async def test_keyword_empty_filters_return_all_matches(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    found = await keyword_ids(pool, "oak", SearchFilters(), LIMIT)
    assert sorted(found) == sorted([ids["both"], ids["chair"]])


async def test_keyword_price_range_is_inclusive(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    f = SearchFilters(price_min_cents=LOW_PRICE, price_max_cents=MID_PRICE)
    found = await keyword_ids(pool, "oak lamp", f, LIMIT)
    assert sorted(found) == sorted([ids["both"], ids["lamp"]])


async def test_keyword_combined_colour_and_price(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    f = SearchFilters(colour="black", price_min_cents=HIGH_PRICE)
    assert await keyword_ids(pool, "oak lamp", f, LIMIT) == [ids["chair"]]


async def test_keyword_limit(pool: asyncpg.Pool) -> None:
    await seed_lamps(pool)
    assert len(await keyword_ids(pool, "oak lamp", SearchFilters(), 1)) == 1


@pytest.mark.parametrize("limit", [0, -1])
async def test_non_positive_limit_is_rejected(pool: asyncpg.Pool, limit: int) -> None:
    assert InvalidSearchLimit.status_code == INTERNAL_ERROR_STATUS
    with pytest.raises(InvalidSearchLimit):
        await keyword_ids(pool, "lamp", SearchFilters(), limit)
    with pytest.raises(InvalidSearchLimit):
        await vector_ids(pool, one_hot(0), SearchFilters(), limit)


async def test_vector_closest_first(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    hits = await vector_ids(pool, one_hot(1), SearchFilters(), LIMIT)
    assert hits[0][0] == ids["lamp"]
    assert hits[0][1] == pytest.approx(1.0, abs=SIMILARITY_TOLERANCE)
    assert hits[1][1] < hits[0][1]


async def test_vector_similarity_is_cosine_not_distance(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    hits = await vector_ids(pool, scaled(one_hot(1), SCALE), SearchFilters(), LIMIT)
    assert hits[0][0] == ids["lamp"]
    assert hits[0][1] == pytest.approx(1.0, abs=SIMILARITY_TOLERANCE)


async def test_vector_filters_apply(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    hits = await vector_ids(pool, one_hot(1), SearchFilters(colour="brown"), LIMIT)
    assert hit_ids(hits) == [ids["both"]]


async def test_vector_skips_null_embedding(pool: asyncpg.Pool) -> None:
    await seed_lamps(pool)
    missing = await insert_fixture_product(pool, title="Bish4 Cane Stool", embedding=None)
    hits = await vector_ids(pool, one_hot(0), SearchFilters(), LIMIT)
    assert missing not in hit_ids(hits)
    assert len(hits) == PRODUCT_COUNT


async def test_insert_search_event_round_trip(pool: asyncpg.Pool) -> None:
    ids = await seed_lamps(pool)
    row = SearchEventRow(
        trace_id="trace-bish1",
        session_id="session-bishwayan2",
        query_text="black oak lamp",
        has_image=True,
        parsed_filters=SearchFilters(colour="black", in_stock=True),
        config="hybrid_parser",
        result_ids=[ids["both"], ids["lamp"]],
        latency_ms=EVENT_LATENCY_MS,
        result_count=EVENT_COUNT,
    )
    await insert_search_event(pool, row)
    stored = await pool.fetchrow("select * from search_events")
    assert stored is not None
    assert stored["trace_id"] == "trace-bish1"
    assert stored["session_id"] == "session-bishwayan2"
    assert stored["query_text"] == "black oak lamp"
    assert stored["has_image"] is True
    assert stored["config"] == "hybrid_parser"
    assert stored["result_ids"] == [ids["both"], ids["lamp"]]
    assert stored["latency_ms"] == EVENT_LATENCY_MS
    assert stored["result_count"] == EVENT_COUNT
    assert await pool.fetchval("select parsed_filters->>'colour' from search_events") == "black"


async def test_insert_search_event_minimal_row(pool: asyncpg.Pool) -> None:
    await insert_search_event(pool, SearchEventRow(trace_id="trace-bish1"))
    assert await pool.fetchval("select count(*) from search_events") == 1
    assert await pool.fetchval("select parsed_filters from search_events") is None


async def seed_aged_event(pool: asyncpg.Pool, trace_id: str, age: timedelta) -> None:
    await pool.execute(AGED_EVENT_SQL, trace_id, datetime.now(UTC) - age)


async def test_scrub_nulls_text_older_than_cutoff_only(pool: asyncpg.Pool) -> None:
    await seed_aged_event(pool, "trace-old", RETENTION + timedelta(days=1))
    await seed_aged_event(pool, "trace-new", RETENTION - timedelta(days=1))
    scrubbed = await scrub_search_text(pool, datetime.now(UTC) - RETENTION)
    old = await pool.fetchrow(TEXT_SQL, "trace-old")
    new = await pool.fetchrow(TEXT_SQL, "trace-new")
    assert scrubbed == 1
    assert old is not None
    assert old["query_text"] is None
    assert old["session_id"] is None
    assert new is not None
    assert new["query_text"] == "old walnut table"
    assert new["session_id"] == "session-bish1"
    assert await pool.fetchval("select count(*) from search_events") == EVENT_COUNT


async def test_scrub_works_on_a_row_with_origin_set(pool: asyncpg.Pool) -> None:
    await pool.execute(
        "insert into search_events (trace_id, session_id, query_text, origin, created_at) "
        "values ('trace-old', 'session-bish1', 'old walnut table', 'assistant', $1)",
        datetime.now(UTC) - RETENTION - timedelta(days=1),
    )
    assert await scrub_search_text(pool, datetime.now(UTC) - RETENTION) == 1
    assert await pool.fetchval("select origin from search_events") == "assistant"


async def test_origin_defaults_to_shopper_and_stores_assistant(pool: asyncpg.Pool) -> None:
    await insert_search_event(pool, SearchEventRow(trace_id="trace-bish1"))
    await insert_search_event(pool, SearchEventRow(trace_id="trace-bish2", origin="assistant"))
    rows = await pool.fetch("select trace_id, origin from search_events order by trace_id")
    assert rows[0]["origin"] == "shopper"
    assert rows[1]["origin"] == "assistant"
    with pytest.raises(asyncpg.CheckViolationError):
        await pool.execute("insert into search_events (trace_id, origin) values ('t', 'other')")


async def test_scrub_is_idempotent(pool: asyncpg.Pool) -> None:
    await seed_aged_event(pool, "trace-old", RETENTION + timedelta(days=1))
    assert await scrub_search_text(pool, datetime.now(UTC) - RETENTION) == 1
    assert await scrub_search_text(pool, datetime.now(UTC) - RETENTION) == 0


async def test_scrub_skips_eval_rows(pool: asyncpg.Pool) -> None:
    await seed_aged_event(pool, "eval-bish1", RETENTION + timedelta(days=1))
    scrubbed = await scrub_search_text(pool, datetime.now(UTC) - RETENTION)
    kept = await pool.fetchrow(TEXT_SQL, "eval-bish1")
    assert scrubbed == 0
    assert kept is not None
    assert kept["query_text"] == "old walnut table"


async def test_trigger_still_rejects_other_updates_and_deletes(pool: asyncpg.Pool) -> None:
    await seed_aged_event(pool, "trace-old", RETENTION + timedelta(days=1))
    await seed_aged_event(pool, "trace-new", RETENTION - timedelta(days=1))
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute("update search_events set result_count = 5 where trace_id = 'trace-old'")
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute(
            "update search_events set query_text = null, result_count = 5 "
            "where trace_id = 'trace-old'"
        )
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute(
            "update search_events set query_text = null where trace_id = 'trace-new'"
        )
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute(
            "update search_events set query_text = null, origin = 'assistant' "
            "where trace_id = 'trace-old'"
        )
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute("delete from search_events where trace_id = 'trace-old'")
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute("delete from search_events")
