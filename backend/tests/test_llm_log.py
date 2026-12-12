import asyncio
from datetime import date

import asyncpg
import pytest
from pydantic import BaseModel

from app.core import llm_log
from app.core.llm_log import CallLog
from app.core.llm_types import CallSpec
from app.core.llm_wire import ResponseMeta
from app.core.repo import LlmCallRow, insert_llm_call

BUDGET_MICROUSD = 150_000
INSERT_DELAY_S = 0.05
TODAY = date(2026, 12, 12)


class SlowInsert:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.scope: asyncio.Timeout | None = None
        self.pool = pool

    async def __call__(self, pool: asyncpg.Pool, row: LlmCallRow) -> None:
        if self.scope is not None:
            self.scope.reschedule(asyncio.get_running_loop().time())
        await asyncio.sleep(INSERT_DELAY_S)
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
    log = CallLog(pool, BUDGET_MICROUSD, today)
    spec = CallSpec(task="parse_query", prompt_version="parse-v1", model="test/model")
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(None) as scope:
            slow.scope = scope
            await log.run(spec, send, parse)
    assert await pool.fetchval("select count(*) from llm_calls where task = 'parse_query'") == 1
