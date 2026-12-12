from datetime import date

import asyncpg

from app.core.clock import utc_today
from app.core.deps import AppDeps
from app.core.errors import BudgetExceeded
from app.core.repo import spend_today_microusd


async def check_spend(pool: asyncpg.Pool, budget: int, today: date) -> None:
    if await spend_today_microusd(pool, today) >= budget:
        raise BudgetExceeded(f"daily budget of {budget} microusd spent")


async def ensure_budget(deps: AppDeps) -> None:
    await check_spend(deps.pool, deps.settings.daily_budget_microusd, utc_today())
