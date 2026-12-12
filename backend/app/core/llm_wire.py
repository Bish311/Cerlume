import base64

from pydantic import BaseModel, Field, ValidationError

from app.core.errors import LlmOutputInvalid
from app.core.llm_types import ToolCall, ToolTurn

IMAGE_DATA_URL_PREFIX = "data:image/webp;base64,"


class UsageMeta(BaseModel):
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost: float | None = None


class ResponseMeta(BaseModel):
    provider: str | None = None
    usage: UsageMeta | None = None


class FunctionWire(BaseModel):
    name: str
    arguments: str


class ToolCallWire(BaseModel):
    id: str
    function: FunctionWire


class MessageWire(BaseModel):
    content: str | None = None
    tool_calls: list[ToolCallWire] | None = None


class ChoiceWire(BaseModel):
    message: MessageWire


class ChatWire(BaseModel):
    choices: list[ChoiceWire] = Field(min_length=1)


class EmbeddingItemWire(BaseModel):
    embedding: list[float]


class EmbeddingWire(BaseModel):
    data: list[EmbeddingItemWire] = Field(min_length=1)


def build_extra_body(reasoning: str, provider_order: list[str]) -> dict[str, object]:
    body: dict[str, object] = {"usage": {"include": True}, "reasoning": {"effort": reasoning}}
    if provider_order:
        body["provider"] = {"order": provider_order, "allow_fallbacks": False}
    return body


def json_schema_format(
    output_model: type[BaseModel], override: dict[str, object] | None = None
) -> dict[str, object]:
    schema = output_model.model_json_schema() if override is None else override
    return {
        "type": "json_schema",
        "json_schema": {"name": output_model.__name__, "schema": schema, "strict": True},
    }


def embed_input_override(text: str, image_webp: bytes | None) -> dict[str, object]:
    if image_webp is None:
        return {}
    encoded = base64.b64encode(image_webp).decode("ascii")
    parts: list[dict[str, object]] = []
    if text.strip():
        parts.append({"type": "text", "text": text})
    parts.append({"type": "image_url", "image_url": {"url": IMAGE_DATA_URL_PREFIX + encoded}})
    return {"input": [{"content": parts}]}


def parse_json[T: BaseModel](output_model: type[T], payload: dict[str, object]) -> T:
    try:
        chat = ChatWire.model_validate(payload)
        return output_model.model_validate_json(chat.choices[0].message.content or "")
    except ValidationError as error:
        raise LlmOutputInvalid(str(error)) from error


def parse_tool_turn(payload: dict[str, object]) -> ToolTurn:
    try:
        message = ChatWire.model_validate(payload).choices[0].message
    except ValidationError as error:
        raise LlmOutputInvalid(str(error)) from error
    calls: list[ToolCall] = []
    for wire in message.tool_calls or []:
        calls.append(
            ToolCall(id=wire.id, name=wire.function.name, arguments_json=wire.function.arguments)
        )
    return ToolTurn(content=message.content, tool_calls=calls)


def parse_embedding(payload: dict[str, object], dim: int) -> list[float]:
    try:
        vector = EmbeddingWire.model_validate(payload).data[0].embedding
    except ValidationError as error:
        raise LlmOutputInvalid(str(error)) from error
    if len(vector) != dim:
        raise LlmOutputInvalid(f"embedding has {len(vector)} dimensions, expected {dim}")
    return vector
