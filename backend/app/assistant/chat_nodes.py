from langgraph.config import get_stream_writer
from langgraph.runtime import get_runtime

from app.assistant.guardrails import extract_product_ids, is_grounded
from app.assistant.prompts import (
    CORRECTION_MESSAGE,
    EMPTY_REPLY,
    PROMPT_VERSION,
    TOOL_LIMIT_NOTICE,
    TOOL_LIMIT_RESULT,
)
from app.assistant.schemas import (
    CHAT_MAX_TOKENS,
    CHAT_TIMEOUT_S,
    MAX_TOOL_CALLS,
    SAFE_FALLBACK_REPLY,
    ChatEvent,
    ChatState,
    ChatUpdate,
)
from app.assistant.tools import TOOL_SPECS, run_tool
from app.core.deps import AppDeps
from app.core.llm_types import ToolCall, ToolRequest

CHAT_TASK = "chat"


def emit(event: ChatEvent) -> None:
    get_stream_writer()(event)


def build_request(deps: AppDeps, messages: list[dict[str, object]]) -> ToolRequest:
    return ToolRequest(
        task=CHAT_TASK,
        prompt_version=PROMPT_VERSION,
        model=deps.settings.live_model,
        reasoning=deps.settings.chat_reasoning,
        messages=messages,
        tools=TOOL_SPECS,
        max_tokens=CHAT_MAX_TOKENS,
        timeout_s=CHAT_TIMEOUT_S,
    )


def wire_calls(calls: list[ToolCall]) -> list[dict[str, object]]:
    wired: list[dict[str, object]] = []
    for call in calls:
        function = {"name": call.name, "arguments": call.arguments_json}
        wired.append({"id": call.id, "type": "function", "function": function})
    return wired


async def agent(state: ChatState) -> ChatUpdate:
    deps = get_runtime(AppDeps).context
    exhausted = state.executed >= MAX_TOOL_CALLS
    sent = list(state.messages)
    if exhausted:
        sent.append({"role": "system", "content": TOOL_LIMIT_NOTICE})
    turn = await deps.llm.chat_with_tools(build_request(deps, sent))
    if turn.tool_calls and not exhausted:
        assistant: dict[str, object] = {
            "role": "assistant",
            "content": turn.content,
            "tool_calls": wire_calls(turn.tool_calls),
        }
        return {"messages": [*state.messages, assistant], "pending": turn.tool_calls}
    return {"pending": [], "candidate": (turn.content or "").strip()}


async def tools(state: ChatState) -> ChatUpdate:
    deps = get_runtime(AppDeps).context
    messages = list(state.messages)
    ctx = state.ctx.model_copy(deep=True)
    executed = state.executed
    for call in state.pending:
        content = TOOL_LIMIT_RESULT
        if executed < MAX_TOOL_CALLS:
            result = await run_tool(deps, call)
            executed += 1
            ctx.ids.update(result.ids)
            ctx.prices_cents.update(result.prices_cents)
            emit(("status", result.status.model_dump()))
            content = result.payload
        messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
    return {"messages": messages, "ctx": ctx, "executed": executed, "pending": []}


def cited_ids(text: str) -> list[str]:
    ids: list[str] = []
    for id in extract_product_ids(text):
        if str(id) not in ids:
            ids.append(str(id))
    return ids


async def finalize(state: ChatState) -> ChatUpdate:
    if state.candidate and is_grounded(state.candidate, state.ctx):
        emit(("answer", {"text": state.candidate, "product_ids": cited_ids(state.candidate)}))
        return {"done": True}
    if state.retried:
        emit(("answer", {"text": SAFE_FALLBACK_REPLY, "product_ids": []}))
        return {"done": True}
    rejected: dict[str, object] = {"role": "assistant", "content": state.candidate or EMPTY_REPLY}
    correction: dict[str, object] = {"role": "user", "content": CORRECTION_MESSAGE}
    return {"messages": [*state.messages, rejected, correction], "retried": True, "candidate": ""}
