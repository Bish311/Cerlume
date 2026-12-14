import asyncio

import asyncpg
import pytest

from app.assistant.chat_nodes import CHAT_TASK
from app.core.budget import check_spend
from app.core.clock import utc_today
from app.core.config import Settings
from app.core.errors import BudgetExceeded
from app.core.llm import EMBED_TASK
from app.core.repo import read_budget_day, reserve_budget, settle_budget
from app.ingestion.nodes_enrich import ENRICH_TASK
from app.search.query_parser import PARSER_TASK
from eval.judge import JUDGE_TASK
from eval.paraphrase import PARAPHRASE_TASK
from tests.db import seed_budget_day

BUDGET = 1000
HALF_AND_MORE = 600
ACTUAL = 150
LLM_TASKS = [CHAT_TASK, EMBED_TASK, ENRICH_TASK, PARSER_TASK, JUDGE_TASK, PARAPHRASE_TASK]


async def test_concurrent_reservations_cannot_exceed_cap(pool: asyncpg.Pool) -> None:
    day = utc_today()
    first, second = await asyncio.gather(
        reserve_budget(pool, day, HALF_AND_MORE, BUDGET),
        reserve_budget(pool, day, HALF_AND_MORE, BUDGET),
    )
    assert sorted([first, second]) == [False, True]
    assert (await read_budget_day(pool, day)).reserved_microusd == HALF_AND_MORE


async def test_first_reservation_above_the_cap_is_refused(pool: asyncpg.Pool) -> None:
    day = utc_today()
    assert await reserve_budget(pool, day, BUDGET + 1, BUDGET) is False
    assert await pool.fetchval("select count(*) from budget_days") == 0


async def test_reservation_up_to_the_cap_is_allowed(pool: asyncpg.Pool) -> None:
    day = utc_today()
    assert await reserve_budget(pool, day, BUDGET, BUDGET) is True
    assert await reserve_budget(pool, day, 1, BUDGET) is False


async def test_settle_moves_reserved_to_spent(pool: asyncpg.Pool) -> None:
    day = utc_today()
    assert await reserve_budget(pool, day, HALF_AND_MORE, BUDGET) is True
    await settle_budget(pool, day, HALF_AND_MORE, ACTUAL)
    current = await read_budget_day(pool, day)
    assert current.reserved_microusd == 0
    assert current.spent_microusd == ACTUAL


async def test_missing_day_reads_as_zero(pool: asyncpg.Pool) -> None:
    current = await read_budget_day(pool, utc_today())
    assert current.reserved_microusd == 0
    assert current.spent_microusd == 0


async def test_spend_below_the_budget_passes(pool: asyncpg.Pool) -> None:
    await seed_budget_day(pool, utc_today(), spent=BUDGET - 1, reserved=0)
    await check_spend(pool, BUDGET, utc_today())


async def test_spend_exactly_at_the_budget_is_blocked(pool: asyncpg.Pool) -> None:
    await seed_budget_day(pool, utc_today(), spent=BUDGET, reserved=0)
    with pytest.raises(BudgetExceeded, match=f"daily budget of {BUDGET} microusd spent"):
        await check_spend(pool, BUDGET, utc_today())


async def test_check_spend_counts_reserved(pool: asyncpg.Pool) -> None:
    await seed_budget_day(pool, utc_today(), spent=BUDGET // 2, reserved=BUDGET // 2)
    with pytest.raises(BudgetExceeded):
        await check_spend(pool, BUDGET, utc_today())


async def test_check_spend_passes_with_no_row_for_the_day(pool: asyncpg.Pool) -> None:
    await check_spend(pool, BUDGET, utc_today())


@pytest.mark.parametrize("task", LLM_TASKS)
def test_every_llm_task_has_a_reservation(settings: Settings, task: str) -> None:
    assert settings.reserve_microusd[task] > 0
