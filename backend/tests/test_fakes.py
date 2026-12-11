import math

import asyncpg
import pytest
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import LlmTimeout
from app.core.llm import OpenRouterLlm
from app.core.llm_types import JsonRequest, LlmClient, ToolCall, ToolRequest, ToolTurn
from tests.fakes import FakeLlm

TASK = "parse_query"
EMBED_DIM = 1024
NORM_TOLERANCE = 1e-9


class Colour(BaseModel):
    colour: str


def request() -> JsonRequest[Colour]:
    return JsonRequest(
        task=TASK,
        prompt_version="fake-v1",
        model="fake/model",
        reasoning="low",
        messages=[],
        output_model=Colour,
        max_tokens=16,
        timeout_s=1.0,
    )


def tool_request() -> ToolRequest:
    return ToolRequest(
        task="assistant_turn",
        prompt_version="fake-v1",
        model="fake/model",
        reasoning="low",
        messages=[],
        tools=[],
        max_tokens=16,
        timeout_s=1.0,
    )


def norm(vector: list[float]) -> float:
    total = 0.0
    for value in vector:
        total += value * value
    return math.sqrt(total)


async def test_json_responses_are_consumed_in_order_and_errors_raised() -> None:
    fake = FakeLlm(json_responses={TASK: [Colour(colour="oak"), LlmTimeout()]})
    assert await fake.complete_json(request()) == Colour(colour="oak")
    with pytest.raises(LlmTimeout):
        await fake.complete_json(request())
    assert fake.calls == [TASK, TASK]


async def test_tool_turns_are_consumed_in_order() -> None:
    turn = ToolTurn(
        content=None, tool_calls=[ToolCall(id="c1", name="search", arguments_json="{}")]
    )
    fake = FakeLlm(tool_turns=[turn])
    assert await fake.chat_with_tools(tool_request()) == turn
    assert fake.calls == ["assistant_turn"]


async def test_embed_is_deterministic_and_normalised() -> None:
    fake = FakeLlm()
    first = await fake.embed("walnut", None)
    second = await fake.embed("walnut", None)
    other = await fake.embed("walnut", b"img")
    assert first == second
    assert first != other
    assert len(first) == EMBED_DIM
    assert abs(norm(first) - 1.0) < NORM_TOLERANCE
    assert fake.calls == ["embed", "embed", "embed"]


async def test_fake_and_real_client_satisfy_the_protocol(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    fake: LlmClient = FakeLlm()
    real: LlmClient = OpenRouterLlm(settings, pool)
    assert fake is not real
