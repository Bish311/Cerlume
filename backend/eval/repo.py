import asyncpg

from eval.schemas import AboProduct, TraceCost
from eval.templates import Combo

ABO_PRODUCTS_SQL = """
select id::text as id, source_id, title, brand, price_cents, category, colour, material
from products where source = 'abo' and source_id is not null order by source_id
"""
COMBOS_SQL = """
select distinct category, colour, material from products
where category is not null and colour is not null and material is not null
"""
TRACE_COSTS_SQL = """
select trace_id, coalesce(sum(cost_microusd), 0)::bigint as cost,
  (count(*) filter (where not ok))::int as failed
from llm_calls where trace_id = any($1::text[]) group by trace_id
"""


async def list_abo_products(pool: asyncpg.Pool) -> list[AboProduct]:
    products: list[AboProduct] = []
    for record in await pool.fetch(ABO_PRODUCTS_SQL):
        products.append(AboProduct.model_validate(dict(record)))
    return products


async def distinct_combos(pool: asyncpg.Pool) -> set[Combo]:
    combos: set[Combo] = set()
    for record in await pool.fetch(COMBOS_SQL):
        combos.add((record["category"], record["colour"], record["material"]))
    return combos


async def trace_costs(pool: asyncpg.Pool, trace_ids: list[str]) -> dict[str, TraceCost]:
    costs: dict[str, TraceCost] = {}
    for record in await pool.fetch(TRACE_COSTS_SQL, trace_ids):
        costs[record["trace_id"]] = TraceCost(
            cost_microusd=record["cost"], failed_calls=record["failed"]
        )
    return costs
