import asyncio
from datetime import date

import asyncpg
import pytest
from pydantic import BaseModel

from app.core import budget, llm_log
from app.core.errors import BudgetExceeded, LlmTimeout
from app.core.llm_log import CallLog
from app.core.llm_types import CallSpec
from app.core.llm_wire import ResponseMeta, UsageMeta
from app.core.repo import LlmCallRow, insert_llm_call, read_budget_day
from tests.db import seed_budget_day

BUDGET_MICROUSD = 150_000
TODAY = date(2026, 12, 12)
RESERVES = {"parse_query": 500}
SPEC = CallSpec(task="parse_query", prompt_version="parse-v1", model="test/model")
COST_USD = 0.00015
COST_MICROUSD = 150


class SlowInsert:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.scope: asyncio.Timeout | None = None
        self.pool = pool

    async def __call__(self, pool: asyncpg.Pool, row: LlmCallRow) -> None:
        if self.scope is not None:
            self.scope.reschedule(asyncio.get_running_loop().time())
        await asyncio.sleep(0)
        await insert_llm_call(self.pool, row)


def today() -> date:
    return TODAY


def parse(payload: dict[str, object]) -> str:
    return "done"


async def send() -> BaseModel:
    return ResponseMeta()


async def test_row_is_written_when_caller_times_out_during_insert(
    pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    slow = SlowInsert(pool)
    monkeypatch.setattr(llm_log, "insert_llm_call", slow)
    log = CallLog(pool, BUDGET_MICROUSD, RESERVES, today)
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(None) as scope:
            slow.scope = scope
            await log.run(SPEC, send, parse)
    assert await pool.fetchval("select count(*) from llm_calls where task = 'parse_query'") == 1


async def failing_send() -> BaseModel:
    raise RuntimeError("provider down")


async def costed_send() -> BaseModel:
    return ResponseMeta(usage=UsageMeta(cost=COST_USD))


async def test_successful_call_settles_the_logged_cost(pool: asyncpg.Pool) -> None:
    log = CallLog(pool, BUDGET_MICROUSD, RESERVES, today)
    await log.run(SPEC, costed_send, parse)
    current = await read_budget_day(pool, TODAY)
    assert current.reserved_microusd == 0
    assert current.spent_microusd == COST_MICROUSD


async def test_failed_call_releases_reservation(pool: asyncpg.Pool) -> None:
    log = CallLog(pool, BUDGET_MICROUSD, RESERVES, today)
    with pytest.raises(RuntimeError, match="provider down"):
        await log.run(SPEC, failing_send, parse)
    current = await read_budget_day(pool, TODAY)
    assert current.reserved_microusd == 0
    assert current.spent_microusd == 0
    assert await pool.fetchval("select count(*) from llm_calls where ok = false") == 1


async def test_reservation_released_on_cancel(pool: asyncpg.Pool) -> None:
    started = asyncio.Event()

    async def hanging_send() -> BaseModel:
        started.set()
        await asyncio.Event().wait()
        return ResponseMeta()

    log = CallLog(pool, BUDGET_MICROUSD, RESERVES, today)
    call = asyncio.create_task(log.run(SPEC, hanging_send, parse))
    await started.wait()
    assert (await read_budget_day(pool, TODAY)).reserved_microusd == RESERVES["parse_query"]
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    current = await read_budget_day(pool, TODAY)
    assert current.reserved_microusd == 0
    assert current.spent_microusd == RESERVES["parse_query"]
    assert await pool.fetchval("select count(*) from llm_calls where ok = false") == 1


async def test_timed_out_call_settles_at_its_reservation(pool: asyncpg.Pool) -> None:
    async def timing_out_send() -> BaseModel:
        raise LlmTimeout("provider timed out")

    log = CallLog(pool, BUDGET_MICROUSD, RESERVES, today)
    with pytest.raises(LlmTimeout):
        await log.run(SPEC, timing_out_send, parse)
    current = await read_budget_day(pool, TODAY)
    assert current.reserved_microusd == 0
    assert current.spent_microusd == RESERVES["parse_query"]


async def test_call_is_refused_when_the_reservation_does_not_fit(pool: asyncpg.Pool) -> None:
    await seed_budget_day(pool, TODAY, spent=BUDGET_MICROUSD - 100, reserved=0)
    log = CallLog(pool, BUDGET_MICROUSD, RESERVES, today)
    with pytest.raises(BudgetExceeded):
        await log.run(SPEC, costed_send, parse)
    current = await read_budget_day(pool, TODAY)
    assert current.reserved_microusd == 0
    assert current.spent_microusd == BUDGET_MICROUSD - 100


async def test_reservation_released_when_cancelled_during_reserve(
    pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    committed = asyncio.Event()
    release = asyncio.Event()
    real_reserve = budget.reserve_budget

    async def slow_reserve(pool: asyncpg.Pool, day: date, amount: int, cap: int) -> bool:
        reserved = await real_reserve(pool, day, amount, cap)
        committed.set()
        await release.wait()
        return reserved

    monkeypatch.setattr(budget, "reserve_budget", slow_reserve)
    log = CallLog(pool, BUDGET_MICROUSD, RESERVES, today)
    call = asyncio.create_task(log.run(SPEC, send, parse))
    await committed.wait()
    call.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await call
    current = await read_budget_day(pool, TODAY)
    assert current.reserved_microusd == 0
    assert current.spent_microusd == 0
