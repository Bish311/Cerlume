from typing import Protocol

from pydantic import BaseModel


class CallSpec(BaseModel):
    task: str
    prompt_version: str
    model: str


class JsonRequest[T: BaseModel](CallSpec):
    reasoning: str
    messages: list[dict[str, object]]
    output_model: type[T]
    max_tokens: int
    timeout_s: float
    json_schema: dict[str, object] | None = None


class ToolCall(BaseModel):
    id: str
    name: str
    arguments_json: str


class ToolTurn(BaseModel):
    content: str | None
    tool_calls: list[ToolCall]


class ToolRequest(CallSpec):
    reasoning: str
    messages: list[dict[str, object]]
    tools: list[dict[str, object]]
    max_tokens: int
    timeout_s: float


class LlmClient(Protocol):
    async def complete_json[T: BaseModel](self, req: JsonRequest[T]) -> T: ...

    async def chat_with_tools(self, req: ToolRequest) -> ToolTurn: ...

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]: ...
