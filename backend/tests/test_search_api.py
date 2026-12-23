import asyncio
import dataclasses
import io
from typing import Any

import asyncpg
import pytest
from PIL import Image

from app.core.cache import CachedQuery, QueryCache, create_redis
from app.core.config import Settings
from app.core.errors import BudgetExceeded, LlmTimeout, LlmUnavailable
from app.core.logging import trace_id_var
from app.ingestion.images import MAX_UPLOAD_BYTES, compress_image
from app.search import query_embed, retrieval, service
from app.search.hybrid import MIN_RESULTS_BEFORE_RELAX
from app.search.query_embed import cache_key
from app.search.query_parser import PARSER_TASK
from app.search.repo import SearchEventRow
from app.search.schemas import SearchRequest
from app.search.service import search
from tests.api_support import DEMO_ID, api_client, demo_headers, other_demo_headers
from tests.db import RedisClient, insert_fixture_product
from tests.fakes import FakeLlm
from tests.ingest_support import make_image
from tests.search_support import (
    LAMP_TITLES,
    EmbedFailLlm,
    SlowEmbedLlm,
    TraceLlm,
    hit_ids,
    parse_script,
    post_search,
    seed_lamps,
    wire,
)

OK = 200
UNAUTHORIZED = 401
UNPROCESSABLE = 422
TOO_MANY = 429
TOO_LARGE = 413
UNSUPPORTED = 415
BAD_GATEWAY = 502
GATEWAY_TIMEOUT = 504
TINY_TIMEOUT_S = 0.05
OVER_QUERY_SIZE = (4001, 3000)
UNAVAILABLE = 503
UNREACHABLE_URL = "redis://localhost:1/0"
CLIENT_IP = "127.0.0.1"
SEARCH_LIMIT = 60
TWO_EVENTS = 2
THREE_KEYS = 3
IMAGE_COLOUR = (40, 90, 160)
CHEAP_CENTS = 5000
UNFLOORED = 0.0
STRICT_FLOOR = 0.5
IMPOSSIBLE_FLOOR = 1.5
UNSET_FILTERS = {
    "category": None,
    "colour": None,
    "material": None,
    "style": None,
    "shape": None,
    "price_min_cents": None,
    "price_max_cents": None,
    "in_stock": None,
}


def mine_ids(body: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    for hit in body["hits"]:
        if hit["product"]["is_mine"]:
            ids.append(hit["product"]["id"])
    return ids


async def event_rows(pool: asyncpg.Pool) -> list[asyncpg.Record]:
    return await pool.fetch("select * from search_events")


async def test_hybrid_text_search_logs_one_event(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
        response = await post_search(api, {"text": "lamp", "session_id": "Bish1-session"})
    body = response.json()
    rows = await event_rows(pool)
    assert response.status_code == OK
    assert len(body["hits"]) == len(LAMP_TITLES)
    assert len(rows) == 1
    assert rows[0]["trace_id"] == body["trace_id"] == response.headers["x-trace-id"]
    assert rows[0]["query_text"] == "lamp"
    assert rows[0]["config"] == "hybrid_parser"
    assert rows[0]["session_id"] == "Bish1-session"
    assert rows[0]["has_image"] is False
    assert rows[0]["result_count"] == len(LAMP_TITLES)
    assert len(rows[0]["result_ids"]) == len(LAMP_TITLES)


async def test_soft_colour_with_one_match_is_relaxed(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(wire("lamp", colour="black"))) as api:
        response = await post_search(api, {"text": "black lamp"})
    body = response.json()
    assert body["relaxed"] == ["colour"]
    assert len(body["hits"]) > 1
    assert body["parsed"]["colour"] == "black"


async def test_soft_colour_with_enough_matches_is_not_relaxed(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(wire("lamp", colour="brown"))) as api:
        body = (await post_search(api, {"text": "brown lamp"})).json()
    assert body["relaxed"] == []
    assert len(body["hits"]) == len(LAMP_TITLES) - 1


async def test_explicit_filter_is_hard_and_reported(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
        body = (await post_search(api, {"text": "lamp", "filters": '{"colour": "black"}'})).json()
    assert len(body["hits"]) == 1
    assert body["relaxed"] == []
    assert body["parsed"]["colour"] == "black"


async def test_parser_timeout_still_returns_hits(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(LlmTimeout("slow"))) as api:
        body = (await post_search(api, {"text": "lamp"})).json()
    assert len(body["hits"]) == len(LAMP_TITLES)
    assert body["parsed"] == UNSET_FILTERS
    assert body["relaxed"] == []


async def test_vector_only_makes_no_parse_call(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        response = await post_search(api, {"text": "lamp", "config": "vector_only"})
    assert response.status_code == OK
    assert PARSER_TASK not in llm.calls
    assert llm.calls == ["embed"]


async def test_second_identical_search_uses_the_cache(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        first = await post_search(api, {"text": "lamp"})
        calls_after_first = list(llm.calls)
        second = await post_search(api, {"text": " Lamp "})
    assert calls_after_first == [PARSER_TASK, "embed"]
    assert llm.calls == calls_after_first
    assert hit_ids(first.json()) == hit_ids(second.json())
    assert len(await event_rows(pool)) == TWO_EVENTS


async def test_search_never_returns_private(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    private_id = await insert_fixture_product(
        pool, title="lamp", category="lamp", visibility="private", image_key="private.webp"
    )
    llm = parse_script(wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        cold = await post_search(api, {"text": "lamp"})
        warm = await post_search(api, {"text": "lamp"})
    assert llm.calls == [PARSER_TASK, "embed"]
    assert hit_ids(cold.json())
    assert str(private_id) not in hit_ids(cold.json())
    assert str(private_id) not in hit_ids(warm.json())
    assert hit_ids(cold.json()) == hit_ids(warm.json())


async def test_search_is_mine_follows_the_caller_not_the_cache(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    own_id = await insert_fixture_product(
        pool, title="lamp", category="lamp", created_by=DEMO_ID, image_key="own.webp"
    )
    llm = parse_script(wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        anonymous = await post_search(api, {"text": "lamp"})
        owner = await post_search(api, {"text": "lamp"}, headers=demo_headers())
        stranger = await post_search(api, {"text": "lamp"}, headers=other_demo_headers())
        anonymous_again = await post_search(api, {"text": "lamp"})
    assert llm.calls == [PARSER_TASK, "embed"]
    assert mine_ids(anonymous.json()) == []
    assert mine_ids(owner.json()) == [str(own_id)]
    assert mine_ids(stranger.json()) == []
    assert mine_ids(anonymous_again.json()) == []
    assert "created_by" not in owner.json()["hits"][0]["product"]


async def test_search_with_a_bad_token_is_unauthorized(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_search(api, {"text": "lamp"}, headers={"Authorization": "Bearer x"})
    assert response.status_code == UNAUTHORIZED


async def test_image_only_search_never_returns_private(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    private_id = await insert_fixture_product(pool, visibility="private")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_search(api, {}, image=make_image((1, 2, 3)))
    assert str(private_id) not in hit_ids(response.json())


async def test_use_cache_false_calls_the_model_every_time(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(wire("lamp"), wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        request = SearchRequest(text="lamp", use_cache=False)
        await search(api.deps, request)
        await search(api.deps, request)
    assert llm.calls == [PARSER_TASK, "embed", PARSER_TASK, "embed"]
    assert await redis.dbsize() == 0


async def test_unreachable_redis_still_returns_hits(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    broken = create_redis(UNREACHABLE_URL)
    try:
        async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
            deps = dataclasses.replace(api.deps, cache=QueryCache(broken, 60))
            response = await search(deps, SearchRequest(text="lamp"))
    finally:
        await broken.aclose()
    assert len(response.hits) == len(LAMP_TITLES)


async def test_61st_search_in_an_hour_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    await redis.set(f"rl:search:ip:{CLIENT_IP}:0", str(SEARCH_LIMIT - 1))
    async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
        sixtieth = await post_search(api, {"text": "lamp", "config": "vector_only"})
        sixty_first = await post_search(api, {"text": "lamp", "config": "vector_only"})
    assert sixtieth.status_code == OK
    assert sixty_first.status_code == TOO_MANY
    assert sixty_first.json()["error"] == "rate_limited"


@pytest.mark.parametrize(
    "data",
    [
        {"text": "lamp\x00"},
        {"text": "lamp", "session_id": "Bish1\x00"},
        {"text": "lamp", "filters": "{not json"},
        {"text": "lamp", "filters": '{"colour": "puce"}'},
        {"text": "lamp", "filters": '{"unknown": 1}'},
        {"text": "lamp", "cleared": "{not json"},
        {"text": "lamp", "cleared": '["brand"]'},
        {"text": "lamp", "cleared": '"colour"'},
        {"text": "lamp", "config": "other"},
        {},
        {"text": "   "},
    ],
)
async def test_bad_requests_are_unprocessable(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient, data: dict[str, str]
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_search(api, data)
    assert response.status_code == UNPROCESSABLE
    assert response.json()["error"] in {"invalid_request", "invalid_search_request"}
    assert await event_rows(pool) == []


@pytest.mark.parametrize(
    "data",
    [
        {"text": "lamp", "config": "other"},
        {"text": "lamp", "filters": "{not json"},
        {"text": "lamp", "cleared": '["brand"]'},
        {},
        {"text": "   "},
    ],
)
async def test_malformed_search_does_not_use_quota(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient, data: dict[str, str]
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_search(api, data)
    assert response.status_code == UNPROCESSABLE
    assert await redis.dbsize() == 0


async def test_embed_failure_with_text_falls_back_to_keywords(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = EmbedFailLlm(BudgetExceeded("daily budget"))
    async with api_client(settings, pool, llm) as api:
        response = await post_search(api, {"text": "lamp", "config": "hybrid"})
    assert response.status_code == OK
    assert len(response.json()["hits"]) == len(LAMP_TITLES)
    assert (
        await redis.get(cache_key(settings, SearchRequest(text="lamp", config="hybrid"), None))
        is None
    )


async def test_image_only_embed_failure_is_an_error(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, EmbedFailLlm(LlmUnavailable("down"))) as api:
        down = await post_search(api, {}, make_image(IMAGE_COLOUR))
    async with api_client(settings, pool, EmbedFailLlm(BudgetExceeded("spent"))) as api:
        spent = await post_search(api, {}, make_image(IMAGE_COLOUR))
    assert down.status_code == BAD_GATEWAY
    assert spent.status_code == UNAVAILABLE
    assert await event_rows(pool) == []


async def test_image_only_returns_vector_hits_and_applies_the_floor(
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await seed_lamps(pool)
    image = make_image(IMAGE_COLOUR)
    preview = compress_image(image).preview_webp
    twin = await insert_fixture_product(
        pool,
        title="Bish7 Twin Lamp",
        image_key="twin.webp",
        embedding=await FakeLlm().embed("", preview),
    )
    monkeypatch.setattr(retrieval, "IMAGE_ONLY_MIN_SIMILARITY", UNFLOORED)
    async with api_client(settings, pool, FakeLlm()) as api:
        everything = (await post_search(api, {}, image)).json()
        monkeypatch.setattr(retrieval, "IMAGE_ONLY_MIN_SIMILARITY", STRICT_FLOOR)
        floored = (await post_search(api, {}, image)).json()
        monkeypatch.setattr(retrieval, "IMAGE_ONLY_MIN_SIMILARITY", IMPOSSIBLE_FLOOR)
        empty = (await post_search(api, {}, image)).json()
    assert hit_ids(everything)[0] == str(twin)
    assert len(everything["hits"]) > 1
    assert hit_ids(floored) == [str(twin)]
    assert floored["hits"][0]["score"] == pytest.approx(1.0, abs=1e-3)
    assert empty["hits"] == []
    rows = await event_rows(pool)
    assert rows[0]["has_image"] is True
    assert rows[0]["query_text"] is None


async def test_image_with_text_embeds_jointly_in_one_call(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        response = await post_search(api, {"text": "lamp"}, make_image(IMAGE_COLOUR))
    assert response.status_code == OK
    assert llm.calls == [PARSER_TASK, "embed"]
    assert len(response.json()["hits"]) == len(LAMP_TITLES)


async def test_vector_only_and_hybrid_parser_do_not_share_a_cache_entry(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        await post_search(api, {"text": "lamp", "config": "vector_only"})
        await post_search(api, {"text": "lamp", "config": "hybrid_parser"})
    assert llm.calls == ["embed", PARSER_TASK, "embed"]
    vector_key = cache_key(settings, SearchRequest(text="lamp", config="vector_only"), None)
    parser_key = cache_key(settings, SearchRequest(text="lamp"), None)
    assert vector_key != parser_key
    assert await redis.get(vector_key) is not None
    assert await redis.get(parser_key) is not None


def test_image_with_text_key_differs_from_text_only_key(settings: Settings) -> None:
    preview = compress_image(make_image(IMAGE_COLOUR)).preview_webp
    text_only = cache_key(settings, SearchRequest(text="lamp"), None)
    both = cache_key(settings, SearchRequest(text="lamp"), preview)
    image_only = cache_key(settings, SearchRequest(image=preview), preview)
    again = cache_key(settings, SearchRequest(text="  LAMP "), preview)
    assert len({text_only, both, image_only}) == THREE_KEYS
    assert both == again


async def test_corrupt_cache_entry_is_a_miss(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(wire("lamp"))
    async with api_client(settings, pool, llm) as api:
        key = cache_key(settings, SearchRequest(text="lamp"), None)
        bad: dict[str, Any] = {"category": "not-a-category", "text": "lamp"}
        await api.deps.cache.put(key, CachedQuery(parsed=bad, embedding=await llm.embed("x", None)))
        llm.calls.clear()
        response = await post_search(api, {"text": "lamp"})
    assert response.status_code == OK
    assert llm.calls == [PARSER_TASK, "embed"]


async def test_event_insert_failure_does_not_fail_the_search(
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await seed_lamps(pool)

    async def broken(*args: object) -> None:
        raise asyncpg.PostgresError("insert failed")

    monkeypatch.setattr(service, "insert_search_event", broken)
    async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
        response = await post_search(api, {"text": "lamp"})
    assert response.status_code == OK
    assert len(response.json()["hits"]) == len(LAMP_TITLES)
    assert await event_rows(pool) == []


async def test_oversized_query_image_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_search(api, {}, b"\x00" * (MAX_UPLOAD_BYTES + 1))
    assert response.status_code == TOO_LARGE
    assert response.json()["error"] == "upload_too_large"


async def test_non_image_query_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        fake = await post_search(api, {}, b"not an image")
        wrong_type = await post_search(api, {}, make_image(IMAGE_COLOUR), "text/plain")
    assert fake.status_code == UNSUPPORTED
    assert wrong_type.status_code == UNSUPPORTED


async def test_failed_parse_is_not_cached(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(LlmTimeout("slow"), LlmTimeout("slow"))
    async with api_client(settings, pool, llm) as api:
        first = await post_search(api, {"text": "lamp"})
        stored = await redis.get(cache_key(settings, SearchRequest(text="lamp"), None))
        second = await post_search(api, {"text": "lamp"})
    assert first.status_code == second.status_code == OK
    assert stored is None
    assert llm.calls == [PARSER_TASK, "embed", PARSER_TASK, "embed"]


async def test_vector_only_embed_failure_is_an_error(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, EmbedFailLlm(LlmUnavailable("down"))) as api:
        response = await post_search(api, {"text": "lamp", "config": "vector_only"})
    assert response.status_code == BAD_GATEWAY
    assert "hits" not in response.json()


async def test_trace_id_is_never_empty_and_matches_the_event(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
        response = await search(api.deps, SearchRequest(text="lamp"))
    rows = await event_rows(pool)
    assert response.trace_id
    assert rows[0]["trace_id"] == response.trace_id


def test_parser_reasoning_changes_the_cache_key(settings: Settings) -> None:
    deeper = settings.model_copy(update={"parser_reasoning": "medium"})
    request = SearchRequest(text="lamp")
    assert cache_key(settings, request, None) != cache_key(deeper, request, None)


async def test_relaxation_keeps_explicit_hard_filters(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    await insert_fixture_product(
        pool,
        title="Bish7 Black Lamp Stand",
        colour="black",
        category="side-table",
        image_key="stand.webp",
    )
    async with api_client(settings, pool, parse_script(wire("lamp", colour="black"))) as api:
        data = {"text": "black lamp", "filters": '{"category": "lamp"}'}
        body = (await post_search(api, data)).json()
    assert body["relaxed"] == ["colour"]
    assert len(body["hits"]) == len(LAMP_TITLES)
    for hit in body["hits"]:
        assert hit["product"]["category"] == "lamp"


async def test_cleared_colour_drops_the_soft_filter(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(wire("lamp", colour="black"))) as api:
        data = {"text": "black lamp", "cleared": '["colour"]'}
        body = (await post_search(api, data)).json()
    assert body["parsed"]["colour"] is None
    assert body["relaxed"] == []
    assert len(body["hits"]) == len(LAMP_TITLES)


async def test_cleared_price_max_drops_the_hard_filter(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    guess = wire("lamp", price_max_cents=CHEAP_CENTS)
    async with api_client(settings, pool, parse_script(guess)) as api:
        capped = (await post_search(api, {"text": "cheap lamp"})).json()
        data = {"text": "cheap lamp", "cleared": '["price_max_cents"]'}
        freed = (await post_search(api, data)).json()
    assert capped["hits"] == []
    assert capped["parsed"]["price_max_cents"] == CHEAP_CENTS
    assert freed["parsed"]["price_max_cents"] is None
    assert len(freed["hits"]) == len(LAMP_TITLES)


async def seed_black_lamps(pool: asyncpg.Pool, count: int, modern: int) -> None:
    for index in range(count):
        await insert_fixture_product(
            pool,
            title=f"Bish8 Black Lamp {index}",
            colour="black",
            category="lamp",
            style="modern" if index < modern else None,
            image_key=f"black-{index}.webp",
        )


async def test_relaxation_drops_soft_filters_one_at_a_time(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    await seed_black_lamps(pool, 1, 1)
    await insert_fixture_product(
        pool, title="Bish7 Black Lamp Stand", colour="black", category="side-table", image_key="s"
    )
    guess = wire("lamp", colour="black", style="modern", category="lamp")
    async with api_client(settings, pool, parse_script(guess)) as api:
        body = (await post_search(api, {"text": "modern black lamp"})).json()
    assert body["relaxed"] == ["style", "colour"]
    assert len(body["hits"]) == len(LAMP_TITLES) + 1
    assert body["parsed"]["style"] == "modern"
    for hit in body["hits"]:
        assert hit["product"]["category"] == "lamp"


async def test_relaxation_stops_once_enough_hits_are_found(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    await seed_black_lamps(pool, MIN_RESULTS_BEFORE_RELAX - 1, 1)
    guess = wire("lamp", colour="black", style="modern", category="lamp")
    async with api_client(settings, pool, parse_script(guess)) as api:
        body = (await post_search(api, {"text": "modern black lamp"})).json()
    assert body["relaxed"] == ["style"]
    assert len(body["hits"]) == MIN_RESULTS_BEFORE_RELAX
    for hit in body["hits"]:
        assert hit["product"]["colour"] == "black"


async def test_slow_embed_with_text_falls_back_to_keywords(
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await seed_lamps(pool)
    monkeypatch.setattr(query_embed, "QUERY_EMBED_TIMEOUT_S", TINY_TIMEOUT_S)
    async with api_client(settings, pool, SlowEmbedLlm()) as api:
        response = await post_search(api, {"text": "lamp", "config": "hybrid"})
    assert response.status_code == OK
    assert len(response.json()["hits"]) == len(LAMP_TITLES)


async def test_slow_embed_without_fallback_is_a_gateway_timeout(
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await seed_lamps(pool)
    monkeypatch.setattr(query_embed, "QUERY_EMBED_TIMEOUT_S", TINY_TIMEOUT_S)
    async with api_client(settings, pool, SlowEmbedLlm()) as api:
        image_only = await post_search(api, {}, make_image(IMAGE_COLOUR))
        vector_only = await post_search(api, {"text": "lamp", "config": "vector_only"})
    assert image_only.status_code == GATEWAY_TIMEOUT
    assert vector_only.status_code == GATEWAY_TIMEOUT
    assert image_only.json()["error"] == "llm_timeout"
    assert await event_rows(pool) == []


async def test_query_image_over_the_query_pixel_budget_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    flat = io.BytesIO()
    Image.new("1", OVER_QUERY_SIZE).save(flat, format="PNG")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_search(api, {}, flat.getvalue())
    assert response.status_code == UNSUPPORTED
    assert response.json()["error"] == "unsupported_image"


async def test_cancelled_search_still_records_its_event(
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await seed_lamps(pool)
    started = asyncio.Event()
    release = asyncio.Event()
    real_insert = service.insert_search_event

    async def slow_insert(conn: asyncpg.Pool, row: SearchEventRow) -> None:
        started.set()
        await release.wait()
        await real_insert(conn, row)

    monkeypatch.setattr(service, "insert_search_event", slow_insert)
    async with api_client(settings, pool, parse_script(wire("lamp"))) as api:
        task = asyncio.create_task(search(api.deps, SearchRequest(text="lamp")))
        await started.wait()
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert len(await event_rows(pool)) == 1


async def test_direct_search_shares_one_trace_id_with_llm_calls_and_event(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = TraceLlm({PARSER_TASK: [wire("lamp")]})
    async with api_client(settings, pool, llm) as api:
        response = await search(api.deps, SearchRequest(text="lamp"))
    rows = await event_rows(pool)
    assert len(llm.traces) == TWO_EVENTS
    assert set(llm.traces) == {response.trace_id}
    assert rows[0]["trace_id"] == response.trace_id
    assert trace_id_var.get() == ""


async def test_failed_parse_still_applies_the_written_price(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    cheap_id = await insert_fixture_product(
        pool, title="Bish7 Paper Lamp", price_cents=CHEAP_CENTS - 1, image_key="paper.webp"
    )
    llm = parse_script(LlmTimeout("slow"), LlmTimeout("slow"))
    async with api_client(settings, pool, llm) as api:
        first = (await post_search(api, {"text": "lamp under $50"})).json()
        stored = await redis.get(cache_key(settings, SearchRequest(text="lamp under $50"), None))
        second = (await post_search(api, {"text": "lamp under $50"})).json()
    assert hit_ids(first) == hit_ids(second) == [str(cheap_id)]
    assert first["parsed"] == {**UNSET_FILTERS, "price_max_cents": CHEAP_CENTS}
    assert stored is None
    assert llm.calls == [PARSER_TASK, "embed", PARSER_TASK, "embed"]


@pytest.mark.parametrize(
    "extra",
    [
        {"cleared": '["price_max_cents"]'},
        {"filters": '{"price_min_cents": 100}'},
    ],
)
async def test_shopper_price_choice_beats_the_written_price(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient, extra: dict[str, str]
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, parse_script(LlmTimeout("slow"))) as api:
        body = (await post_search(api, {"text": "lamp under $50", **extra})).json()
    assert body["parsed"]["price_max_cents"] is None
    assert len(body["hits"]) == len(LAMP_TITLES)


async def test_failed_parse_with_an_image_is_not_cached(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await seed_lamps(pool)
    llm = parse_script(LlmTimeout("slow"), LlmTimeout("slow"))
    image = make_image(IMAGE_COLOUR)
    async with api_client(settings, pool, llm) as api:
        await post_search(api, {"text": "lamp under $200"}, image)
        await post_search(api, {"text": "lamp under $200"}, image)
    assert llm.calls == [PARSER_TASK, "embed", PARSER_TASK, "embed"]
