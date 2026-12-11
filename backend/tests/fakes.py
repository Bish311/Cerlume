import hashlib
import math
import random

from pydantic import BaseModel

from app.core.errors import CerlumeError, LlmUnavailable
from app.core.llm_types import JsonRequest, ToolRequest, ToolTurn

EMBED_DIM = 1024


class FakeLlm:
    def __init__(
        self,
        json_responses: dict[str, list[BaseModel | CerlumeError]] | None = None,
        tool_turns: list[ToolTurn] | None = None,
    ) -> None:
        self.json_responses = json_responses if json_responses is not None else {}
        self.tool_turns = tool_turns if tool_turns is not None else []
        self.calls: list[str] = []

    async def complete_json[T: BaseModel](self, req: JsonRequest[T]) -> T:
        self.calls.append(req.task)
        queue = self.json_responses.get(req.task, [])
        if not queue:
            raise LlmUnavailable(f"no scripted response for {req.task}")
        scripted = queue.pop(0)
        if isinstance(scripted, CerlumeError):
            raise scripted
        return req.output_model.model_validate(scripted.model_dump())

    async def chat_with_tools(self, req: ToolRequest) -> ToolTurn:
        self.calls.append(req.task)
        if not self.tool_turns:
            raise LlmUnavailable(f"no scripted tool turn for {req.task}")
        return self.tool_turns.pop(0)

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        self.calls.append("embed")
        digest = hashlib.sha256(text.encode("utf-8") + (image_webp or b"")).digest()
        generator = random.Random(digest)
        vector: list[float] = []
        for _ in range(EMBED_DIM):
            vector.append(generator.random())
        total = 0.0
        for value in vector:
            total += value * value
        norm = math.sqrt(total)
        normalised: list[float] = []
        for value in vector:
            normalised.append(value / norm)
        return normalised
