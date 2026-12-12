import asyncpg
import pytest

from app.core.config import Settings
from app.core.logging import trace_id_var
from app.core.repo import LlmCallRow, insert_llm_call
from app.search import retrieval
from eval.aggregate import apply_costs, total_degraded
from eval.repo import trace_costs
from eval.runner import (
    RunContext,
    build_search_request,
    is_image_only,
    needs_image,
    run_search,
    trace_id_for,
    warm_up,
)
from tests.api_support import api_client
from tests.eval_support import query_row
from tests.fakes import FakeLlm
from tests.ingest_support import make_image
from tests.search_support import seed_lamps

RUN_ID = "run1"
FIRST_COST = 1200
SECOND_COST = 300
FAILED = 1
TOTAL_COST = FIRST_COST + SECOND_COST
IMAGE_COLOUR = (40, 90, 160)
UNFLOORED = 0.0


def test_text_slices_send_text_and_no_image() -> None:
    row = query_row("q1", "attribute", query="black metal lamp")
    request = build_search_request(row, "hybrid", False, RUN_ID, None)
    assert request.text == "black metal lamp"
    assert request.image is None
    assert request.session_id == "eval:run1"
    assert request.use_cache is False
    assert request.config == "hybrid"


def test_image_slice_sends_only_the_image() -> None:
    row = query_row("q2", "image", query="Bish1 Oak Lamp", image_id="alt1")
    request = build_search_request(row, "hybrid_parser", True, RUN_ID, b"bytes")
    assert request.text is None
    assert request.image == b"bytes"
    assert request.use_cache is True
    assert needs_image(row)


def test_image_text_slice_sends_both() -> None:
    row = query_row("q3", "image_text", query="black metal lamp", image_id="alt1")
    request = build_search_request(row, "hybrid", False, RUN_ID, b"bytes")
    assert request.text == "black metal lamp"
    assert request.image == b"bytes"


def test_trace_ids_are_prefixed_with_the_run() -> None:
    assert trace_id_for(RUN_ID, 7) == "eval-run1-7"


async def test_run_search_sets_trace_and_session_then_restores_the_trace(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, FakeLlm()) as api:
        context = RunContext(api.deps, "hybrid", False, RUN_ID)
        first = await run_search(context, query_row("q1", query="lamp"), 1, None)
        second = await run_search(context, query_row("q2", query="lamp"), 2, None)
    assert trace_id_var.get() == ""
    assert first.trace_id == "eval-run1-1"
    assert second.trace_id == "eval-run1-2"
    assert len(first.ranked) == len(await pool.fetch("select id from products"))
    assert first.latency_ms > 0
    events = await pool.fetch("select trace_id, session_id from search_events order by trace_id")
    assert events[0]["trace_id"] == "eval-run1-1"
    assert events[0]["session_id"] == "eval:run1"
    assert events[1]["trace_id"] == "eval-run1-2"


async def test_trace_costs_sum_cost_and_count_failed_calls(pool: asyncpg.Pool) -> None:
    rows = (
        LlmCallRow(
            trace_id="eval-run1-1", task="parse_query", model="m", ok=True, cost_microusd=FIRST_COST
        ),
        LlmCallRow(trace_id="eval-run1-1", task="embed", model="m", ok=False),
        LlmCallRow(
            trace_id="eval-run1-2", task="embed", model="m", ok=True, cost_microusd=SECOND_COST
        ),
        LlmCallRow(trace_id="other", task="embed", model="m", ok=False, cost_microusd=9),
    )
    for row in rows:
        await insert_llm_call(pool, row)
    costs = await trace_costs(pool, ["eval-run1-1", "eval-run1-2", "eval-run1-3"])
    assert set(costs) == {"eval-run1-1", "eval-run1-2"}
    assert costs["eval-run1-1"].cost_microusd == FIRST_COST
    assert costs["eval-run1-1"].failed_calls == FAILED
    assert costs["eval-run1-2"].failed_calls == 0


async def test_run_costs_flow_into_results_and_flag_degradation(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    await seed_lamps(pool)
    await insert_llm_call(
        pool, LlmCallRow(trace_id="eval-run1-1", task="parse_query", model="m", ok=False)
    )
    await insert_llm_call(
        pool,
        LlmCallRow(
            trace_id="eval-run1-2", task="embed", model="m", ok=True, cost_microusd=TOTAL_COST
        ),
    )
    async with api_client(settings, pool, FakeLlm()) as api:
        context = RunContext(api.deps, "hybrid", False, RUN_ID)
        results = [
            await run_search(context, query_row("q1", query="lamp"), 1, None),
            await run_search(context, query_row("q2", query="lamp"), 2, None),
        ]
    costed = apply_costs(
        results, await trace_costs(pool, [results[0].trace_id, results[1].trace_id])
    )
    assert total_degraded(costed) == FAILED
    assert costed[1].cost_microusd == TOTAL_COST


async def test_image_query_reaches_search_as_bytes(
    settings: Settings, pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(retrieval, "IMAGE_ONLY_MIN_SIMILARITY", UNFLOORED)
    await seed_lamps(pool)
    async with api_client(settings, pool, FakeLlm()) as api:
        context = RunContext(api.deps, "hybrid", False, RUN_ID)
        row = query_row("q9", "image", query="Bish1 Oak Lamp", image_id="alt1")
        result = await run_search(context, row, 1, make_image(IMAGE_COLOUR))
    assert result.query_id == "q9"
    assert result.slice == "image"
    assert result.ranked


def test_off_catalogue_no_answer_rows_search_by_image_only() -> None:
    row = query_row("n1", "no_answer", query="Bish1 Garden Hose", image_id="offimg1")
    assert is_image_only(row)
    assert needs_image(row)
    request = build_search_request(row, "hybrid", False, RUN_ID, b"bytes")
    assert request.text is None
    assert request.image == b"bytes"
    text_row = query_row("n2", "no_answer", query="pink glass bed")
    assert not is_image_only(text_row)
    assert not needs_image(text_row)


async def test_results_keep_scores_and_the_image_only_flag(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, FakeLlm()) as api:
        context = RunContext(api.deps, "hybrid", False, RUN_ID)
        row = query_row("q9", "image", query="Bish1 Oak Lamp", image_id="alt1")
        result = await run_search(context, row, 1, make_image(IMAGE_COLOUR))
    assert result.image_only
    assert len(result.scores) == len(result.ranked)


async def test_warm_up_searches_under_its_own_trace_and_leaves_no_result(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    await seed_lamps(pool)
    async with api_client(settings, pool, FakeLlm()) as api:
        await warm_up(RunContext(api.deps, "hybrid", True, RUN_ID))
    events = await pool.fetch("select trace_id, session_id from search_events")
    assert len(events) == 1
    assert events[0]["trace_id"] == "eval-run1-warmup"
    assert events[0]["session_id"] == "eval:run1"
    assert trace_id_var.get() == ""
