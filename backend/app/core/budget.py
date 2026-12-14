from datetime import date

import asyncpg

from app.core.clock import utc_today
from app.core.deps import AppDeps
from app.core.errors import BudgetExceeded
from app.core.repo import read_budget_day, reserve_budget, settle_budget


async def check_spend(pool: asyncpg.Pool, budget: int, today: date) -> None:
    held = await read_budget_day(pool, today)
    if held.spent_microusd + held.reserved_microusd >= budget:
        raise BudgetExceeded(f"daily budget of {budget} microusd spent")


class Reservation:
    def __init__(self, pool: asyncpg.Pool, day: date) -> None:
        self._pool = pool
        self._day = day
        self.held = 0

    async def acquire(self, amount: int, cap: int) -> None:
        if not await reserve_budget(self._pool, self._day, amount, cap):
            raise BudgetExceeded(f"daily budget of {cap} microusd spent")
        self.held = amount

    async def settle(self, actual: int) -> None:
        if self.held > 0:
            await settle_budget(self._pool, self._day, self.held, actual)


async def ensure_budget(deps: AppDeps) -> None:
    await check_spend(deps.pool, deps.settings.daily_budget_microusd, utc_today())
