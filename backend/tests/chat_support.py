import asyncio
import json
from uuid import UUID

from app.core.errors import BudgetExceeded
from app.core.llm_types import ToolCall, ToolRequest, ToolTurn
from tests.fakes import FakeLlm

SLOW_TURN_S = 30.0


def get_call(id: UUID, call_id: str = "call-bish1") -> ToolCall:
    return ToolCall(id=call_id, name="get_product", arguments_json=json.dumps({"id": str(id)}))


def tool_turn(id: UUID) -> ToolTurn:
    return ToolTurn(content=None, tool_calls=[get_call(id)])


def answer_turn(text: str) -> ToolTurn:
    return ToolTurn(content=text, tool_calls=[])


class RecordingLlm(FakeLlm):
    def __init__(self, tool_turns: list[ToolTurn] | None = None) -> None:
        super().__init__(tool_turns=tool_turns)
        self.requests: list[ToolRequest] = []

    async def chat_with_tools(self, req: ToolRequest) -> ToolTurn:
        self.requests.append(req)
        return await super().chat_with_tools(req)


class SlowLlm(FakeLlm):
    async def chat_with_tools(self, req: ToolRequest) -> ToolTurn:
        await asyncio.sleep(SLOW_TURN_S)
        return await super().chat_with_tools(req)


class BudgetLlm(FakeLlm):
    async def chat_with_tools(self, req: ToolRequest) -> ToolTurn:
        raise BudgetExceeded("daily budget spent")
