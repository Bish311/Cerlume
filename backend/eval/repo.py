import asyncpg

from app.core.errors import EvalFailure
from app.core.llm import EMBED_TASK
from app.search.query_parser import PARSER_TASK
from eval.schemas import AboProduct, CallRate, CallRates, TraceCost
from eval.templates import Combo

ABO_PRODUCTS_SQL = """
select id::text as id, source_id, title, brand, price_cents, category, colour, material
from products where source = 'abo' and source_id is not null order by source_id
"""
COMBOS_SQL = """
select distinct category, colour, material from products
where category is not null and colour is not null and material is not null
"""
RATES_SQL = """
select task, count(*)::int as total, (count(*) filter (where not ok))::int as failed
from llm_calls where trace_id = any($1::text[]) and task = any($2::text[]) group by task
"""
TASK_SPEND_SQL = """
select count(*)::int as calls, coalesce(sum(cost_microusd), 0)::bigint as cost
from llm_calls where task = $1 and trace_id like $2 and ok
"""
TRACE_COSTS_SQL = """
select trace_id, coalesce(sum(cost_microusd), 0)::bigint as cost,
  (count(*) filter (where not ok))::int as failed,
  (count(*) filter (where error like 'BudgetExceeded%'))::int as stops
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
            cost_microusd=record["cost"],
            failed_calls=record["failed"],
            budget_stops=record["stops"],
        )
    return costs


async def call_rates(pool: asyncpg.Pool, trace_ids: list[str]) -> CallRates:
    found: dict[str, CallRate] = {}
    for record in await pool.fetch(RATES_SQL, trace_ids, [PARSER_TASK, EMBED_TASK]):
        found[record["task"]] = CallRate(failed=record["failed"], total=record["total"])
    empty = CallRate(failed=0, total=0)
    return CallRates(parse=found.get(PARSER_TASK, empty), embed=found.get(EMBED_TASK, empty))


async def task_spend(pool: asyncpg.Pool, task: str, trace_prefix: str) -> tuple[int, int]:
    record = await pool.fetchrow(TASK_SPEND_SQL, task, trace_prefix + "%")
    if record is None:
        raise EvalFailure("spend query returned no row")
    return int(record["calls"]), int(record["cost"])
