import asyncpg

from app.core.clock import utc_today
from app.core.config import Settings
from app.core.errors import EvalFailure
from app.core.repo import spend_today_microusd
from eval.schemas import TraceCost

MIN_REMAINING_MICROUSD = 50_000


def ensure_no_budget_stops(costs: dict[str, TraceCost]) -> None:
    stops = 0
    for cost in costs.values():
        stops += cost.budget_stops
    if stops:
        raise EvalFailure(f"{stops} calls hit the daily budget, so the run is not valid")


def ensure_remaining(spent_microusd: int, budget_microusd: int) -> None:
    remaining = budget_microusd - spent_microusd
    if remaining < MIN_REMAINING_MICROUSD:
        raise EvalFailure(
            f"only {remaining} microusd of the daily budget is left, "
            f"need at least {MIN_REMAINING_MICROUSD}"
        )


async def ensure_budget_available(pool: asyncpg.Pool, settings: Settings) -> None:
    spent = await spend_today_microusd(pool, utc_today())
    ensure_remaining(spent, settings.daily_budget_microusd)
