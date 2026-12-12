import asyncpg

from eval.no_answer import absent_combos, no_answer_rows
from eval.repo import distinct_combos, list_abo_products
from tests.db import insert_fixture_product

SEED = 3
FIXTURE_PRICE_CENTS = 12900
WANTED = 6
COUNT_SQL = "select count(*) from products where category = $1 and colour = $2 and material = $3"
SEEDED = (
    ("lamp", "black", "metal"),
    ("lamp", "white", "metal"),
    ("sofa", "black", "fabric"),
    ("sofa", "grey", "leather"),
)


async def seed_catalog(pool: asyncpg.Pool) -> None:
    for index, (category, colour, material) in enumerate(SEEDED):
        await insert_fixture_product(
            pool,
            source="abo",
            source_id=f"B0Bish{index}",
            title=f"Bish{index} Item",
            brand="Bishwayan2 Works",
            category=category,
            colour=colour,
            material=material,
            image_key=f"item-{index}.webp",
            image_url=f"http://localhost:8000/images/item-{index}.webp",
        )
    await insert_fixture_product(pool, title="Bish9 Upload", category="rug", colour="tan")


async def test_list_abo_products_skips_uploads_and_orders_by_source_id(
    pool: asyncpg.Pool,
) -> None:
    await seed_catalog(pool)
    products = await list_abo_products(pool)
    assert len(products) == len(SEEDED)
    assert products[0].source_id == "B0Bish0"
    assert products[0].brand == "Bishwayan2 Works"
    assert products[0].price_cents == FIXTURE_PRICE_CENTS


async def test_distinct_combos_only_returns_fully_described_products(
    pool: asyncpg.Pool,
) -> None:
    await seed_catalog(pool)
    assert await distinct_combos(pool) == set(SEEDED)


async def test_no_answer_combinations_match_no_product_in_sql(pool: asyncpg.Pool) -> None:
    await seed_catalog(pool)
    existing = await distinct_combos(pool)
    chosen = absent_combos(existing, WANTED, SEED)
    assert len(chosen) == WANTED
    for category, colour, material in chosen:
        assert await pool.fetchval(COUNT_SQL, category, colour, material) == 0
    assert absent_combos(existing, WANTED, SEED) == chosen


async def test_no_answer_rows_have_empty_relevant_sets(pool: asyncpg.Pool) -> None:
    await seed_catalog(pool)
    rows = no_answer_rows(await distinct_combos(pool), WANTED, SEED)
    assert len(rows) == WANTED
    for row in rows:
        assert row.slice == "no_answer"
        assert row.relevant == {}
