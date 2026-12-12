from app.core.clock import utc_today
from app.core.deps import AppDeps
from app.core.errors import BudgetExceeded
from app.core.repo import spend_today_microusd


async def ensure_budget(deps: AppDeps) -> None:
    spent = await spend_today_microusd(deps.pool, utc_today())
    budget = deps.settings.daily_budget_microusd
    if spent >= budget:
        raise BudgetExceeded(f"daily budget of {budget} microusd spent")
