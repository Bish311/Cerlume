import asyncio
import json
import logging
from datetime import UTC, datetime
from typing import cast

import asyncpg
import httpx2
import pytest

from app.core import llm as llm_module
from app.core import llm_wire
from app.core.clock import utc_today
from app.core.config import Settings
from app.core.errors import BudgetExceeded, LlmOutputInvalid, LlmTimeout, LlmUnavailable
from app.core.llm import OpenRouterLlm
from app.core.repo import (
    SPEND_TODAY_SQL,
    LlmCallRow,
    insert_llm_call,
    read_budget_day,
    spend_today_microusd,
)
from tests.db import seed_budget_day
from tests.llm_support import (
    CHAT_TASK,
    EMBED_DIM,
    FIXED_TOKENS_IN,
    FIXED_TOKENS_OUT,
    LIVE_TASK,
    PROMPT_VERSION,
    BrokenPool,
    Colour,
    HangingTransport,
    ScriptedTransport,
    build_llm,
    chat_response,
    embedding_response,
    error_response,
    fail_today,
    json_request,
    models_response,
    tool_call_response,
    tool_request,
)

MAX_TOKENS = 64
SEEDED_COST_MICROUSD = 7
SEEDED_TRACE = "trace-seeded"
EXPECTED_COST_MICROUSD = 123
BACKOFF_FIRST_S = 0.5
BACKOFF_SECOND_S = 1.0
TOTAL_ATTEMPTS = 3
SPENT_MICROUSD = 150_000
DAY_BEFORE_END = datetime(2026, 12, 9, 23, 59, 59, tzinfo=UTC)
DAY_START = datetime(2026, 12, 10, 0, 0, tzinfo=UTC)
DAY_LAST = datetime(2026, 12, 10, 23, 59, 59, tzinfo=UTC)
DAY_AFTER_START = datetime(2026, 12, 11, 0, 0, tzinfo=UTC)
SHORT_WARM_TIMEOUT_S = 0.05
IMAGE_BYTES = b"bish1-image"
OVERRIDE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {"colour": {"type": "string", "enum": ["black", "other"]}},
}


async def test_complete_json_parses_and_logs_cost(
    settings: Settings, pool: asyncpg.Pool, trace_id: str
) -> None:
    transport = ScriptedTransport([chat_response('{"colour": "walnut"}')])
    llm, _ = build_llm(settings, pool, transport)
    result = await llm.complete_json(json_request(settings))
    assert result == Colour(colour="walnut")
    rows = await pool.fetch("select * from llm_calls")
    assert len(rows) == 1
    row = rows[0]
    assert row["cost_microusd"] == EXPECTED_COST_MICROUSD
    assert row["ok"] is True
    assert row["error"] is None
    assert row["prompt_version"] == PROMPT_VERSION
    assert row["task"] == LIVE_TASK
    assert row["model"] == settings.live_model
    assert row["provider"] == "TestProvider"
    assert row["tokens_in"] == FIXED_TOKENS_IN
    assert row["tokens_out"] == FIXED_TOKENS_OUT
    assert row["trace_id"] == trace_id
    assert row["latency_ms"] >= 0


async def test_request_body_carries_schema_reasoning_and_provider(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    configured = settings.model_copy(update={"provider_order": ["TestProvider"]})
    transport = ScriptedTransport([chat_response('{"colour": "walnut"}')])
    llm, _ = build_llm(configured, pool, transport)
    await llm.complete_json(json_request(configured))
    body = transport.bodies[0]
    assert body["model"] == configured.live_model
    assert body["max_tokens"] == MAX_TOKENS
    assert body["usage"] == {"include": True}
    assert body["reasoning"] == {"effort": "low"}
    assert body["provider"] == {"order": ["TestProvider"], "allow_fallbacks": False}
    response_format = body["response_format"]
    assert isinstance(response_format, dict)
    assert response_format["type"] == "json_schema"


async def test_request_body_uses_schema_override(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([chat_response('{"colour": "walnut"}')])
    llm, _ = build_llm(settings, pool, transport)
    request = json_request(settings).model_copy(update={"json_schema": OVERRIDE_SCHEMA})
    await llm.complete_json(request)
    response_format = transport.bodies[0]["response_format"]
    assert isinstance(response_format, dict)
    wrapper = cast(dict[str, object], response_format["json_schema"])
    assert wrapper["schema"] == OVERRIDE_SCHEMA
    assert wrapper["name"] == "Colour"
    assert wrapper["strict"] is True


async def test_aclose_closes_http_client(settings: Settings, pool: asyncpg.Pool) -> None:
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(ScriptedTransport([]).handle))
    llm = OpenRouterLlm(settings, pool, http_client=client)
    await llm.aclose()
    assert client.is_closed


async def test_warm_calls_models_once(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([models_response()])
    llm, _ = build_llm(settings, pool, transport)
    assert await llm.warm() is None
    assert transport.paths == ["/api/v1/models"]


async def test_warm_swallows_upstream_failure(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([error_response(500)])
    llm, _ = build_llm(settings, pool, transport)
    assert await llm.warm() is None
    assert transport.hits == 1


async def test_warm_gives_up_after_its_timeout(
    settings: Settings, pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(llm_module, "WARM_TIMEOUT_S", SHORT_WARM_TIMEOUT_S)
    transport = HangingTransport()
    llm, _ = build_llm(settings, pool, transport)
    assert await llm.warm() is None
    assert transport.started.is_set()


async def test_provider_omitted_when_order_empty(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([chat_response('{"colour": "walnut"}')])
    llm, _ = build_llm(settings, pool, transport)
    await llm.complete_json(json_request(settings))
    assert "provider" not in transport.bodies[0]


async def test_retries_once_on_429_then_succeeds(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([error_response(429), chat_response('{"colour": "oak"}')])
    llm, sleeper = build_llm(settings, pool, transport)
    result = await llm.complete_json(json_request(settings))
    assert result.colour == "oak"
    assert sleeper.delays == [BACKOFF_FIRST_S]
    assert await pool.fetchval("select count(*) from llm_calls") == 1


async def test_retries_exhausted_raise_unavailable_and_log_one_error_row(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    transport = ScriptedTransport([error_response(503), error_response(503), error_response(503)])
    llm, sleeper = build_llm(settings, pool, transport)
    with pytest.raises(LlmUnavailable):
        await llm.complete_json(json_request(settings))
    assert transport.hits == TOTAL_ATTEMPTS
    assert sleeper.delays == [BACKOFF_FIRST_S, BACKOFF_SECOND_S]
    rows = await pool.fetch("select ok, error from llm_calls")
    assert len(rows) == 1
    assert rows[0]["ok"] is False
    assert rows[0]["error"]


async def test_timeouts_exhausted_raise_llm_timeout(settings: Settings, pool: asyncpg.Pool) -> None:
    scripted = [httpx2.ReadTimeout("slow")] * TOTAL_ATTEMPTS
    transport = ScriptedTransport(list(scripted))
    llm, _ = build_llm(settings, pool, transport)
    with pytest.raises(LlmTimeout):
        await llm.complete_json(json_request(settings))
    assert transport.hits == TOTAL_ATTEMPTS
    assert await pool.fetchval("select count(*) from llm_calls where ok = false") == 1


async def test_client_error_is_not_retried(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([error_response(400)])
    llm, sleeper = build_llm(settings, pool, transport)
    with pytest.raises(LlmUnavailable):
        await llm.complete_json(json_request(settings))
    assert transport.hits == 1
    assert sleeper.delays == []
    assert await pool.fetchval("select count(*) from llm_calls where ok = false") == 1


async def test_invalid_output_raises_and_logs_error_row(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    transport = ScriptedTransport([chat_response('{"colour": 5}')])
    llm, _ = build_llm(settings, pool, transport)
    with pytest.raises(LlmOutputInvalid):
        await llm.complete_json(json_request(settings))
    rows = await pool.fetch("select ok, error, cost_microusd from llm_calls")
    assert len(rows) == 1
    assert rows[0]["ok"] is False
    assert rows[0]["error"]
    assert rows[0]["cost_microusd"] == EXPECTED_COST_MICROUSD


async def test_budget_exceeded_blocks_before_http(settings: Settings, pool: asyncpg.Pool) -> None:
    await seed_budget_day(pool, utc_today(), spent=SPENT_MICROUSD, reserved=0)
    transport = ScriptedTransport([])
    llm, _ = build_llm(settings, pool, transport)
    with pytest.raises(BudgetExceeded):
        await llm.complete_json(json_request(settings))
    assert transport.hits == 0
    assert await pool.fetchval("select count(*) from llm_calls where ok = false") == 1


async def test_spend_today_ignores_other_days(settings: Settings, pool: asyncpg.Pool) -> None:
    await insert_llm_call(
        pool,
        LlmCallRow(
            trace_id=SEEDED_TRACE,
            task=LIVE_TASK,
            model=settings.live_model,
            cost_microusd=SEEDED_COST_MICROUSD,
            ok=True,
        ),
    )
    created_today = await pool.fetchval(
        "select (created_at at time zone 'utc')::date from llm_calls"
    )
    assert await spend_today_microusd(pool, created_today) == SEEDED_COST_MICROUSD
    assert await spend_today_microusd(pool, created_today.replace(year=2001)) == 0


async def test_unpriced_call_settles_at_reservation(
    settings: Settings, pool: asyncpg.Pool, caplog: pytest.LogCaptureFixture
) -> None:
    logger = logging.getLogger("app.core.llm_log")
    logger.addHandler(caplog.handler)
    try:
        transport = ScriptedTransport([chat_response('{"colour": "walnut"}', cost=None)])
        llm, _ = build_llm(settings, pool, transport)
        await llm.complete_json(json_request(settings))
    finally:
        logger.removeHandler(caplog.handler)
    held = settings.reserve_microusd[LIVE_TASK]
    day = await read_budget_day(pool, utc_today())
    assert day.spent_microusd == held
    assert day.reserved_microusd == 0
    assert "unpriced llm call" in caplog.text
    assert await pool.fetchval("select cost_microusd from llm_calls") is None


async def test_spend_today_uses_utc_day_range(pool: asyncpg.Pool) -> None:
    for stamp in (DAY_BEFORE_END, DAY_START, DAY_LAST, DAY_AFTER_START):
        await pool.execute(
            "insert into llm_calls (created_at, trace_id, task, model, cost_microusd, ok) "
            "values ($1, 'trace-bish1', 'enrich', 'bish1-model', $2, true)",
            stamp,
            SEEDED_COST_MICROUSD,
        )
    assert await spend_today_microusd(pool, DAY_START.date()) == 2 * SEEDED_COST_MICROUSD
    async with pool.acquire() as conn:
        await conn.execute("set enable_seqscan = off")
        plan = await conn.fetchval(
            "explain (format json) " + SPEND_TODAY_SQL.replace("$1", "'2026-12-10'::date")
        )
    assert "llm_calls_created_at_idx" in plan


async def test_chat_with_tools_parses_tool_calls(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([tool_call_response()])
    llm, _ = build_llm(settings, pool, transport)
    turn = await llm.chat_with_tools(tool_request(settings))
    assert turn.content is None
    assert len(turn.tool_calls) == 1
    assert turn.tool_calls[0].id == "call-1"
    assert turn.tool_calls[0].name == "search_products"
    assert json.loads(turn.tool_calls[0].arguments_json) == {"q": "walnut table"}
    assert await pool.fetchval("select task from llm_calls") == CHAT_TASK


async def test_embed_returns_configured_dim(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([embedding_response()])
    llm, _ = build_llm(settings, pool, transport)
    vector = await llm.embed("walnut side table", None)
    assert len(vector) == EMBED_DIM
    body = transport.bodies[0]
    assert body["model"] == settings.embed_model
    assert body["dimensions"] == settings.embed_dim
    assert body["input"] == "walnut side table"
    rows = await pool.fetch("select task, cost_microusd from llm_calls")
    assert len(rows) == 1
    assert rows[0]["task"] == "embed"


async def test_embed_with_image_sends_joint_input(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([embedding_response()])
    llm, _ = build_llm(settings, pool, transport)
    await llm.embed("walnut side table", IMAGE_BYTES)
    sent = json.dumps(transport.bodies[0]["input"])
    assert '"text": "walnut side table"' in sent
    assert '"type": "image_url"' in sent
    assert "data:image/webp;base64," in sent


async def test_embed_with_image_and_blank_text_sends_only_the_image(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    transport = ScriptedTransport([embedding_response()])
    llm, _ = build_llm(settings, pool, transport)
    await llm.embed("", IMAGE_BYTES)
    sent = json.dumps(transport.bodies[0]["input"])
    assert '"type": "image_url"' in sent
    assert '"text"' not in json.dumps(transport.bodies[0])


def part_types(override: dict[str, object]) -> list[str]:
    wrapper = cast(list[dict[str, list[dict[str, object]]]], override["input"])
    types: list[str] = []
    for part in wrapper[0]["content"]:
        types.append(str(part["type"]))
    return types


def test_override_drops_a_blank_text_part() -> None:
    for blank in ("", "   ", "\n\t"):
        assert part_types(llm_wire.embed_input_override(blank, IMAGE_BYTES)) == ["image_url"]


def test_override_keeps_both_parts_when_text_is_present() -> None:
    override = llm_wire.embed_input_override("walnut side table", IMAGE_BYTES)
    assert part_types(override) == ["text", "image_url"]
    assert "walnut side table" in json.dumps(override)


def test_override_is_empty_without_an_image() -> None:
    assert llm_wire.embed_input_override("", None) == {}
    assert llm_wire.embed_input_override("walnut", None) == {}


async def test_unexpected_error_logs_one_failed_row(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = ScriptedTransport([])
    llm, _ = build_llm(settings, pool, transport, today=fail_today)
    with pytest.raises(RuntimeError, match="clock failure"):
        await llm.complete_json(json_request(settings))
    rows = await pool.fetch("select ok, error from llm_calls")
    assert len(rows) == 1
    assert rows[0]["ok"] is False
    assert "clock failure" in rows[0]["error"]


async def test_cancelled_call_logs_one_failed_row(settings: Settings, pool: asyncpg.Pool) -> None:
    transport = HangingTransport()
    llm, _ = build_llm(settings, pool, transport)
    task = asyncio.create_task(llm.complete_json(json_request(settings)))
    await transport.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    rows = await pool.fetch("select ok, error from llm_calls")
    assert len(rows) == 1
    assert rows[0]["ok"] is False
    assert rows[0]["error"]


async def test_failing_log_insert_does_not_mask_original_error(settings: Settings) -> None:
    transport = ScriptedTransport([])
    llm, _ = build_llm(settings, cast(asyncpg.Pool, BrokenPool()), transport)
    with pytest.raises(RuntimeError, match="database down"):
        await llm.complete_json(json_request(settings))
