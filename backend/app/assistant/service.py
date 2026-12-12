from collections.abc import AsyncGenerator
from contextlib import aclosing

from app.assistant.graph import run_chat_turn
from app.assistant.schemas import ChatRequest
from app.core.clock import utc_today
from app.core.deps import AppDeps
from app.core.errors import BudgetExceeded
from app.core.repo import spend_today_microusd
from app.core.sse import sse_event


async def ensure_budget(deps: AppDeps) -> None:
    spent = await spend_today_microusd(deps.pool, utc_today())
    budget = deps.settings.daily_budget_microusd
    if spent >= budget:
        raise BudgetExceeded(f"daily budget of {budget} microusd spent")


async def chat_events(deps: AppDeps, req: ChatRequest) -> AsyncGenerator[str]:
    async with aclosing(run_chat_turn(deps, req)) as events:
        async for name, data in events:
            yield sse_event(name, data)
    yield sse_event("done", {})
