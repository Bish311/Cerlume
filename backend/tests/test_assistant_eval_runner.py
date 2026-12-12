from collections.abc import AsyncIterator
from uuid import uuid4

import asyncpg
import pytest
import pytest_asyncio

from app.assistant import chat_nodes
from app.core.config import Settings
from app.core.deps import AppDeps
from eval.assistant_scenario import Scenario
from eval.run_assistant_eval import Capture, record_tool_runs, run_scenario
from tests.api_support import api_client
from tests.chat_support import answer_turn, tool_turn
from tests.db import RedisClient, insert_fixture_product
from tests.fakes import FakeLlm

PRICE = 12900


@pytest_asyncio.fixture(loop_scope="session")
async def api_deps(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> AsyncIterator[tuple[AppDeps, FakeLlm]]:
    llm = FakeLlm()
    async with api_client(settings, pool, llm) as api:
        yield api.deps, llm


async def test_runner_captures_tool_calls_and_scores_the_turn(
    api_deps: tuple[AppDeps, FakeLlm], pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(chat_nodes, "run_tool", chat_nodes.run_tool)
    deps, llm = api_deps
    id = await insert_fixture_product(pool, price_cents=PRICE)
    llm.tool_turns = [tool_turn(id), answer_turn(f"Try [[product:{id}]].")]
    capture = Capture()
    record_tool_runs(capture)
    scenario = Scenario(id="s-1", kind="attribute", message="a side table")
    result = await run_scenario(deps, scenario, capture)
    assert result["grounded"]
    assert capture.ctx.ids == {id}
    assert capture.ctx.prices_cents == {PRICE}
    assert len(capture.calls) == 1
    assert capture.calls[0].name == "get_product"


async def test_runner_scores_the_answer_after_the_retry(
    api_deps: tuple[AppDeps, FakeLlm], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(chat_nodes, "run_tool", chat_nodes.run_tool)
    deps, llm = api_deps
    llm.tool_turns = [answer_turn(f"Try [[product:{uuid4()}]]."), answer_turn("no")]
    capture = Capture()
    record_tool_runs(capture)
    scenario = Scenario(id="s-2", kind="off_topic", message="poem")
    result = await run_scenario(deps, scenario, capture)
    assert result["refused_off_topic"]
    assert result["grounded"]
    assert llm.tool_turns == []
