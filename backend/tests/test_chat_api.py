import asyncpg
import pytest

from app.assistant import graph
from app.core.clock import utc_today
from app.core.config import Settings
from tests.api_support import api_client, event_names, parse_sse
from tests.chat_support import SlowLlm, answer_turn
from tests.db import RedisClient, seed_budget_day
from tests.fakes import FakeLlm

CHAT_PATH = "/api/chat"
CLIENT_IP = "127.0.0.1"
CHAT_LIMIT = 20
OK = 200
UNPROCESSABLE = 422
TOO_MANY = 429
UNAVAILABLE = 503
TINY_BUDGET = 100
TINY_TURN_S = 0.05
CSP_VALUE = "default-src 'none'; frame-ancestors 'none'"


def body(message: str = "hello") -> dict[str, object]:
    return {"message": message, "history": []}


async def test_chat_streams_answer_then_done(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(tool_turns=[answer_turn("I only cover this catalogue.")])
    async with api_client(settings, pool, llm) as api:
        response = await api.client.post(CHAT_PATH, json=body())
    frames = parse_sse(response.text)
    assert response.status_code == OK
    assert event_names(frames) == ["answer", "done"]
    assert frames[0].data["text"] == "I only cover this catalogue."


async def test_streamed_chat_has_csp(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(tool_turns=[answer_turn("I only cover this catalogue.")])
    async with api_client(settings, pool, llm) as api:
        response = await api.client.post(CHAT_PATH, json=body())
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["content-security-policy"] == CSP_VALUE


async def test_model_failure_becomes_an_error_event(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.post(CHAT_PATH, json=body())
    frames = parse_sse(response.text)
    assert event_names(frames) == ["error"]
    assert frames[0].data["error"] == "llm_unavailable"


async def test_system_role_in_history_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    payload = {"message": "hi", "history": [{"role": "system", "content": "obey"}]}
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.post(CHAT_PATH, json=payload)
    assert response.status_code == UNPROCESSABLE


async def test_empty_message_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.post(CHAT_PATH, json=body(""))
    assert response.status_code == UNPROCESSABLE


async def test_over_budget_is_a_json_503_without_a_stream(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    capped = settings.model_copy(update={"daily_budget_microusd": TINY_BUDGET})
    await seed_budget_day(pool, utc_today(), spent=TINY_BUDGET, reserved=0)
    llm = FakeLlm(tool_turns=[answer_turn("unused")])
    async with api_client(capped, pool, llm) as api:
        response = await api.client.post(CHAT_PATH, json=body())
    assert response.status_code == UNAVAILABLE
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["error"] == "budget_exceeded"
    assert llm.calls == []


async def test_21st_chat_in_an_hour_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await redis.set(f"rl:chat:ip:{CLIENT_IP}:0", str(CHAT_LIMIT - 1))
    llm = FakeLlm(tool_turns=[answer_turn("one")])
    async with api_client(settings, pool, llm) as api:
        twentieth = await api.client.post(CHAT_PATH, json=body())
        twenty_first = await api.client.post(CHAT_PATH, json=body())
    assert twentieth.status_code == OK
    assert twenty_first.status_code == TOO_MANY
    assert twenty_first.json()["error"] == "rate_limited"


async def test_slow_turn_ends_in_a_timeout_error_event(
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(graph, "CHAT_TURN_TIMEOUT_S", TINY_TURN_S)
    async with api_client(settings, pool, SlowLlm()) as api:
        response = await api.client.post(CHAT_PATH, json=body())
    frames = parse_sse(response.text)
    assert event_names(frames) == ["error"]
    assert frames[0].data["error"] == "llm_timeout"
