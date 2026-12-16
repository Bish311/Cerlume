from datetime import date

import asyncpg
from pydantic import BaseModel

INSERT_LLM_CALL_SQL = """
insert into llm_calls
  (trace_id, task, model, provider, prompt_version, tokens_in, tokens_out,
   cost_microusd, latency_ms, ok, error)
values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
"""
SPEND_TODAY_SQL = """
select coalesce(sum(cost_microusd), 0)::bigint from llm_calls
where created_at >= ($1::date)::timestamp at time zone 'utc'
  and created_at < ($1::date + 1)::timestamp at time zone 'utc'
"""
RESERVE_BUDGET_SQL = """
insert into budget_days (day, reserved_microusd) values ($1, $2)
on conflict (day) do update set reserved_microusd = budget_days.reserved_microusd + $2
  where budget_days.spent_microusd + budget_days.reserved_microusd + $2 <= $3
returning day
"""
SETTLE_BUDGET_SQL = """
update budget_days set reserved_microusd = reserved_microusd - $2,
  spent_microusd = spent_microusd + $3 where day = $1
"""
READ_BUDGET_DAY_SQL = "select spent_microusd, reserved_microusd from budget_days where day = $1"


class BudgetDay(BaseModel):
    spent_microusd: int = 0
    reserved_microusd: int = 0


class LlmCallRow(BaseModel):
    trace_id: str
    task: str
    model: str
    provider: str | None = None
    prompt_version: str | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_microusd: int | None = None
    latency_ms: int | None = None
    ok: bool
    error: str | None = None


async def insert_llm_call(pool: asyncpg.Pool, row: LlmCallRow) -> None:
    await pool.execute(
        INSERT_LLM_CALL_SQL,
        row.trace_id,
        row.task,
        row.model,
        row.provider,
        row.prompt_version,
        row.tokens_in,
        row.tokens_out,
        row.cost_microusd,
        row.latency_ms,
        row.ok,
        row.error,
    )


async def spend_today_microusd(pool: asyncpg.Pool, today_utc: date) -> int:
    return await pool.fetchval(SPEND_TODAY_SQL, today_utc)


async def reserve_budget(pool: asyncpg.Pool, day: date, amount: int, cap: int) -> bool:
    if amount > cap:
        return False
    return await pool.fetchval(RESERVE_BUDGET_SQL, day, amount, cap) is not None


async def settle_budget(pool: asyncpg.Pool, day: date, reserved: int, actual: int) -> None:
    await pool.execute(SETTLE_BUDGET_SQL, day, reserved, actual)


async def read_budget_day(pool: asyncpg.Pool, day: date) -> BudgetDay:
    record = await pool.fetchrow(READ_BUDGET_DAY_SQL, day)
    if record is None:
        return BudgetDay()
    return BudgetDay(
        spent_microusd=record["spent_microusd"], reserved_microusd=record["reserved_microusd"]
    )
