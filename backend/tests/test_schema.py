import asyncpg
import pytest

from tests.db import insert_fixture_product

OAK_TITLE = "Bish1 Oak Lamp"
NEGATIVE_PRICE_CENTS = -1
EXPECTED_TRIGGER_TABLES = 2


async def test_search_tsv_generated(pool: asyncpg.Pool) -> None:
    await insert_fixture_product(pool, title=OAK_TITLE)
    matched = await pool.fetchval(
        "select count(*) from products where search_tsv @@ plainto_tsquery('english', 'oak')"
    )
    assert matched == 1


async def test_log_rows_are_append_only(pool: asyncpg.Pool) -> None:
    await pool.execute(
        "insert into llm_calls (trace_id, task, model, ok) values ('t1', 'parse', 'm', true)"
    )
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute("update llm_calls set ok = false")
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute("delete from llm_calls")


async def test_search_events_are_append_only(pool: asyncpg.Pool) -> None:
    await pool.execute("insert into search_events (trace_id) values ('t2')")
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute("update search_events set has_image = true")
    with pytest.raises(asyncpg.RaiseError):
        await pool.execute("delete from search_events")


async def test_negative_price_rejected(pool: asyncpg.Pool) -> None:
    with pytest.raises(asyncpg.CheckViolationError):
        await insert_fixture_product(pool, price_cents=NEGATIVE_PRICE_CENTS)


async def test_source_pair_is_unique(pool: asyncpg.Pool) -> None:
    await insert_fixture_product(pool, source="abo", source_id="B0-1")
    with pytest.raises(asyncpg.UniqueViolationError):
        await insert_fixture_product(pool, source="abo", source_id="B0-1")


async def test_rls_enabled_on_all_tables(pool: asyncpg.Pool) -> None:
    flags = await pool.fetch(
        "select c.relname, c.relrowsecurity from pg_class c "
        "join pg_namespace n on n.oid = c.relnamespace "
        "where n.nspname = 'public' and c.relkind in ('r', 'p')"
    )
    names: set[str] = set()
    for row in flags:
        names.add(row["relname"])
        assert row["relrowsecurity"] is True, row["relname"]
    assert {"products", "search_events", "llm_calls", "budget_days"} <= names


async def test_tables_start_empty_each_test(pool: asyncpg.Pool) -> None:
    for table in ("products", "search_events", "llm_calls"):
        assert await pool.fetchval(f"select count(*) from {table}") == 0
