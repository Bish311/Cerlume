import asyncio
import time
from collections.abc import Callable
from datetime import date

import asyncpg

from app.core.errors import BudgetExceeded
from app.core.llm_retry import Send
from app.core.llm_types import CallSpec
from app.core.llm_wire import ResponseMeta
from app.core.logging import get_logger, trace_id_var
from app.core.repo import LlmCallRow, insert_llm_call, spend_today_microusd

MICROUSD_PER_USD = 1_000_000
MS_PER_S = 1000
INTERRUPTED_ERROR = "interrupted"

logger = get_logger(__name__)


def build_call_row(
    spec: CallSpec, meta: ResponseMeta, latency_ms: int, error: str | None
) -> LlmCallRow:
    row = LlmCallRow(
        trace_id=trace_id_var.get(),
        task=spec.task,
        model=spec.model,
        provider=meta.provider,
        prompt_version=spec.prompt_version,
        latency_ms=latency_ms,
        ok=error is None,
        error=error,
    )
    if meta.usage is not None:
        row.tokens_in = meta.usage.prompt_tokens
        row.tokens_out = meta.usage.completion_tokens
        if meta.usage.cost is not None:
            row.cost_microusd = round(meta.usage.cost * MICROUSD_PER_USD)
    return row


class CallLog:
    def __init__(
        self, pool: asyncpg.Pool, daily_budget_microusd: int, today: Callable[[], date]
    ) -> None:
        self._pool = pool
        self._budget = daily_budget_microusd
        self._today = today

    async def run[R](
        self, spec: CallSpec, send: Send, parse: Callable[[dict[str, object]], R]
    ) -> R:
        started = time.monotonic()
        meta = ResponseMeta()
        error: str | None = INTERRUPTED_ERROR
        try:
            await self._check_budget()
            payload = (await send()).model_dump()
            meta = ResponseMeta.model_validate(payload)
            result = parse(payload)
            error = None
            return result
        except Exception as failure:
            error = f"{type(failure).__name__}: {failure}"
            raise
        finally:
            latency_ms = round((time.monotonic() - started) * MS_PER_S)
            await self._record_protected(build_call_row(spec, meta, latency_ms, error))

    async def _record_protected(self, row: LlmCallRow) -> None:
        task = asyncio.ensure_future(self._record(row))
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            await asyncio.shield(task)
            raise

    async def _record(self, row: LlmCallRow) -> None:
        try:
            await insert_llm_call(self._pool, row)
        except Exception:
            if row.ok:
                raise
            logger.exception("could not record failed llm call")

    async def _check_budget(self) -> None:
        spent = await spend_today_microusd(self._pool, self._today())
        if spent >= self._budget:
            raise BudgetExceeded(f"daily budget of {self._budget} microusd spent")
