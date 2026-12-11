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
where (created_at at time zone 'utc')::date = $1
"""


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
