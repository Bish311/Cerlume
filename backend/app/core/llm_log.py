import time
from collections.abc import Callable
from datetime import date

import asyncpg

from app.core.budget import Reservation
from app.core.errors import LlmTimeout
from app.core.llm_retry import Send
from app.core.llm_types import CallSpec
from app.core.llm_wire import ResponseMeta
from app.core.logging import get_logger, trace_id_var
from app.core.repo import LlmCallRow, insert_llm_call
from app.core.shield import shielded

MICROUSD_PER_USD = 1_000_000
MS_PER_S = 1000
INTERRUPTED_ERROR = "interrupted"
TIMEOUT_ERRORS = (TimeoutError, LlmTimeout)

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
        self,
        pool: asyncpg.Pool,
        daily_budget_microusd: int,
        reserves: dict[str, int],
        today: Callable[[], date],
    ) -> None:
        self._pool = pool
        self._budget = daily_budget_microusd
        self._reserves = reserves
        self._today = today

    async def run[R](
        self, spec: CallSpec, send: Send, parse: Callable[[dict[str, object]], R]
    ) -> R:
        started = time.monotonic()
        meta = ResponseMeta()
        error: str | None = INTERRUPTED_ERROR
        reservation: Reservation | None = None
        maybe_billed = False
        try:
            reservation = Reservation(self._pool, self._today())
            await shielded(reservation.acquire(self._reserves[spec.task], self._budget))
            maybe_billed = True
            payload = (await send()).model_dump()
            maybe_billed = False
            meta = ResponseMeta.model_validate(payload)
            result = parse(payload)
            error = None
            return result
        except Exception as failure:
            maybe_billed = maybe_billed and isinstance(failure, TIMEOUT_ERRORS)
            error = f"{type(failure).__name__}: {failure}"
            raise
        finally:
            latency_ms = round((time.monotonic() - started) * MS_PER_S)
            row = build_call_row(spec, meta, latency_ms, error)
            await shielded(self._finish(row, reservation, maybe_billed))

    async def _finish(
        self, row: LlmCallRow, reservation: Reservation | None, maybe_billed: bool
    ) -> None:
        try:
            await self._record(row)
        finally:
            if reservation is not None:
                await self._settle(row, reservation, maybe_billed)

    async def _record(self, row: LlmCallRow) -> None:
        try:
            await insert_llm_call(self._pool, row)
        except Exception:
            if row.ok:
                raise
            logger.exception("could not record failed llm call")

    async def _settle(self, row: LlmCallRow, reservation: Reservation, maybe_billed: bool) -> None:
        unpriced = row.ok and row.cost_microusd is None
        if unpriced:
            logger.warning("unpriced llm call")
        actual = reservation.held if maybe_billed or unpriced else row.cost_microusd or 0
        try:
            await reservation.settle(actual)
        except Exception:
            if row.ok:
                raise
            logger.exception("could not settle budget reservation")
