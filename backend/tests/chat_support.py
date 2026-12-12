import json
from uuid import UUID

from app.core.llm_types import ToolCall, ToolTurn


def get_call(id: UUID, call_id: str = "call-bish1") -> ToolCall:
    return ToolCall(id=call_id, name="get_product", arguments_json=json.dumps({"id": str(id)}))


def tool_turn(id: UUID) -> ToolTurn:
    return ToolTurn(content=None, tool_calls=[get_call(id)])


def answer_turn(text: str) -> ToolTurn:
    return ToolTurn(content=text, tool_calls=[])
