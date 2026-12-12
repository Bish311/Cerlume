import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import aclosing
from functools import cache
from typing import Protocol, cast
from uuid import uuid4

from langgraph.constants import END, START
from langgraph.graph.state import StateGraph

from app.assistant.chat_nodes import agent, finalize, tools
from app.assistant.prompts import build_messages
from app.assistant.schemas import (
    CHAT_MAX_TOKENS,
    CHAT_TIMEOUT_S,
    CHAT_TURN_TIMEOUT_S,
    MAX_TOOL_CALLS,
    SAFE_FALLBACK_REPLY,
    ChatEvent,
    ChatRequest,
    ChatState,
    ChatUpdate,
)
from app.core.deps import AppDeps
from app.core.detached import run_detached
from app.core.errors import LlmTimeout
from app.core.logging import trace_id_var

__all__ = [
    "CHAT_MAX_TOKENS",
    "CHAT_TIMEOUT_S",
    "CHAT_TURN_TIMEOUT_S",
    "MAX_TOOL_CALLS",
    "SAFE_FALLBACK_REPLY",
    "ChatEvent",
    "run_chat_turn",
]


TURN_TIMEOUT_MESSAGE = "chat turn exceeded its time limit"


class CompiledGraph(Protocol):
    def astream(
        self, state: ChatState, *, context: AppDeps, stream_mode: str
    ) -> AsyncGenerator[object]: ...


class GraphBuilder(Protocol):
    def add_node(
        self, name: str, action: Callable[[ChatState], Awaitable[ChatUpdate]]
    ) -> object: ...

    def add_edge(self, start: str, end: str) -> object: ...

    def add_conditional_edges(
        self, source: str, route: Callable[[ChatState], str], targets: list[str]
    ) -> object: ...

    def compile(self) -> CompiledGraph: ...


def route_agent(state: ChatState) -> str:
    return "tools" if state.pending else "finalize"


def route_finalize(state: ChatState) -> str:
    return END if state.done else "agent"


@cache
def build_graph() -> CompiledGraph:
    graph = cast(GraphBuilder, StateGraph(ChatState, context_schema=AppDeps))
    graph.add_node("agent", agent)
    graph.add_node("tools", tools)
    graph.add_node("finalize", finalize)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route_agent, ["tools", "finalize"])
    graph.add_edge("tools", "agent")
    graph.add_conditional_edges("finalize", route_finalize, ["agent", END])
    return graph.compile()


async def run_chat_turn(deps: AppDeps, req: ChatRequest) -> AsyncGenerator[ChatEvent]:
    if not trace_id_var.get():
        trace_id_var.set(uuid4().hex)
    state = ChatState(messages=build_messages(req))
    stream = build_graph().astream(state, context=deps, stream_mode="custom")
    try:
        async with asyncio.timeout(CHAT_TURN_TIMEOUT_S), aclosing(run_detached(stream)) as items:
            async for item in items:
                if isinstance(item, tuple):
                    yield cast(ChatEvent, item)
    except TimeoutError as error:
        raise LlmTimeout(TURN_TIMEOUT_MESSAGE) from error
