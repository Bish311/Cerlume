import asyncio
import json
from collections.abc import Callable
from datetime import date

import asyncpg
import httpx2
from pydantic import BaseModel, ConfigDict

from app.core.clock import utc_today
from app.core.config import Settings
from app.core.llm import OpenRouterLlm
from app.core.llm_types import JsonRequest, ToolRequest

PROMPT_VERSION = "test-v1"
LIVE_TASK = "parse_query"
CHAT_TASK = "chat"
DEFAULT_COST = 0.000123
EMBED_DIM = 1024
FIXED_TOKENS_IN = 11
FIXED_TOKENS_OUT = 7
MAX_TOKENS = 64
REQUEST_TIMEOUT_S = 5.0


class Colour(BaseModel):
    model_config = ConfigDict(extra="forbid")

    colour: str


class ScriptedTransport:
    def __init__(self, responses: list[httpx2.Response | Exception]) -> None:
        self.responses = list(responses)
        self.bodies: list[dict[str, object]] = []
        self.paths: list[str] = []

    @property
    def hits(self) -> int:
        return len(self.bodies)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.paths.append(request.url.path)
        self.bodies.append(json.loads(request.content or b"{}"))
        scripted = self.responses.pop(0)
        if isinstance(scripted, Exception):
            raise scripted
        return scripted


class HangingTransport:
    def __init__(self) -> None:
        self.started = asyncio.Event()

    async def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.started.set()
        await asyncio.Event().wait()
        return error_response(500)


class SleepRecorder:
    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)


def chat_response(content: str, cost: float | None = DEFAULT_COST) -> httpx2.Response:
    usage: dict[str, object] = {
        "prompt_tokens": FIXED_TOKENS_IN,
        "completion_tokens": FIXED_TOKENS_OUT,
        "total_tokens": FIXED_TOKENS_IN + FIXED_TOKENS_OUT,
    }
    if cost is not None:
        usage["cost"] = cost
    body: dict[str, object] = {
        "id": "gen-1",
        "object": "chat.completion",
        "created": 1,
        "model": "test/model",
        "provider": "TestProvider",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": content},
            }
        ],
        "usage": usage,
    }
    return httpx2.Response(200, json=body)


def tool_call_response() -> httpx2.Response:
    message: dict[str, object] = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call-1",
                "type": "function",
                "function": {"name": "search_products", "arguments": '{"q": "walnut table"}'},
            }
        ],
    }
    body: dict[str, object] = {
        "id": "gen-2",
        "object": "chat.completion",
        "created": 1,
        "model": "test/model",
        "choices": [{"index": 0, "finish_reason": "tool_calls", "message": message}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8, "cost": 0.00005},
    }
    return httpx2.Response(200, json=body)


def embedding_response(dim: int = EMBED_DIM) -> httpx2.Response:
    vector = [0.5] * dim
    body: dict[str, object] = {
        "object": "list",
        "model": "test/embed",
        "data": [{"object": "embedding", "index": 0, "embedding": vector}],
        "usage": {"prompt_tokens": 4, "total_tokens": 4, "cost": 0.00001},
    }
    return httpx2.Response(200, json=body)


def models_response() -> httpx2.Response:
    model = {"id": "test/model", "object": "model", "created": 1, "owned_by": "TestProvider"}
    return httpx2.Response(200, json={"object": "list", "data": [model]})


def error_response(status: int) -> httpx2.Response:
    return httpx2.Response(status, json={"error": {"message": "nope", "code": status}})


def json_request(settings: Settings) -> JsonRequest[Colour]:
    return JsonRequest(
        task=LIVE_TASK,
        prompt_version=PROMPT_VERSION,
        model=settings.live_model,
        reasoning="low",
        messages=[{"role": "user", "content": "walnut table"}],
        output_model=Colour,
        max_tokens=MAX_TOKENS,
        timeout_s=REQUEST_TIMEOUT_S,
    )


def tool_request(settings: Settings) -> ToolRequest:
    return ToolRequest(
        task=CHAT_TASK,
        prompt_version=PROMPT_VERSION,
        model=settings.live_model,
        reasoning="low",
        messages=[{"role": "user", "content": "find a walnut table"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "search_products",
                    "parameters": {"type": "object", "properties": {}},
                },
            }
        ],
        max_tokens=MAX_TOKENS,
        timeout_s=REQUEST_TIMEOUT_S,
    )


def build_llm(
    settings: Settings,
    pool: asyncpg.Pool,
    transport: ScriptedTransport | HangingTransport,
    today: Callable[[], date] = utc_today,
) -> tuple[OpenRouterLlm, SleepRecorder]:
    recorder = SleepRecorder()
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(transport.handle))
    llm = OpenRouterLlm(settings, pool, http_client=client, sleep=recorder, today=today)
    return llm, recorder


class BrokenPool:
    async def fetchval(self, query: str, *args: object) -> int:
        raise RuntimeError("database down")

    async def execute(self, query: str, *args: object) -> str:
        raise ConnectionError("insert failed")


def fail_today() -> date:
    raise RuntimeError("clock failure")
