import asyncpg
import pytest

from app.core.budget import check_spend
from app.core.clock import utc_today
from app.core.errors import BudgetExceeded
from app.core.repo import LlmCallRow, insert_llm_call

BUDGET = 500


async def spend(pool: asyncpg.Pool, microusd: int) -> None:
    row = LlmCallRow(
        trace_id="trace-bish1", task="enrich", model="m", ok=True, cost_microusd=microusd
    )
    await insert_llm_call(pool, row)


async def test_spend_below_the_budget_passes(pool: asyncpg.Pool) -> None:
    await spend(pool, BUDGET - 1)
    await check_spend(pool, BUDGET, utc_today())


async def test_spend_exactly_at_the_budget_is_blocked(pool: asyncpg.Pool) -> None:
    await spend(pool, BUDGET)
    with pytest.raises(BudgetExceeded, match=f"daily budget of {BUDGET} microusd spent"):
        await check_spend(pool, BUDGET, utc_today())
