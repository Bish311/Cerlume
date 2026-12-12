from collections.abc import AsyncGenerator
from contextlib import aclosing

from app.assistant.graph import run_chat_turn
from app.assistant.schemas import ChatRequest
from app.core.deps import AppDeps
from app.core.sse import sse_event


async def chat_events(deps: AppDeps, req: ChatRequest) -> AsyncGenerator[str]:
    async with aclosing(run_chat_turn(deps, req)) as events:
        async for name, data in events:
            yield sse_event(name, data)
    yield sse_event("done", {})
