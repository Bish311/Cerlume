import asyncpg
import pytest

from app.core.config import Settings
from app.core.errors import EvalFailure
from app.core.repo import LlmCallRow, insert_llm_call
from eval.guards import (
    MIN_REMAINING_MICROUSD,
    ensure_budget_available,
    ensure_no_budget_stops,
    ensure_remaining,
)
from eval.repo import call_rates, trace_costs
from eval.schemas import TraceCost

BUDGET_ERROR = "BudgetExceeded: daily budget of 150000 microusd spent"
BOTH_FAILED = 2
BUDGET = 200_000
SPENT = 120_000


def test_a_budget_stop_aborts_the_run() -> None:
    costs = {
        "eval-run1-1": TraceCost(cost_microusd=1, failed_calls=0),
        "eval-run1-2": TraceCost(cost_microusd=1, failed_calls=1, budget_stops=1),
    }
    with pytest.raises(EvalFailure):
        ensure_no_budget_stops(costs)


def test_runs_without_budget_stops_pass() -> None:
    ensure_no_budget_stops({"eval-run1-1": TraceCost(cost_microusd=1, failed_calls=1)})


def test_remaining_budget_must_cover_the_minimum() -> None:
    ensure_remaining(BUDGET - MIN_REMAINING_MICROUSD, BUDGET)
    with pytest.raises(EvalFailure):
        ensure_remaining(BUDGET - MIN_REMAINING_MICROUSD + 1, BUDGET)


async def test_trace_costs_count_budget_stops(pool: asyncpg.Pool) -> None:
    await insert_llm_call(
        pool,
        LlmCallRow(trace_id="eval-run1-1", task="embed", model="m", ok=False, error=BUDGET_ERROR),
    )
    await insert_llm_call(
        pool,
        LlmCallRow(
            trace_id="eval-run1-1", task="embed", model="m", ok=False, error="LlmTimeout: slow"
        ),
    )
    costs = await trace_costs(pool, ["eval-run1-1"])
    assert costs["eval-run1-1"].failed_calls == BOTH_FAILED
    assert costs["eval-run1-1"].budget_stops == 1


async def test_call_rates_count_parse_and_embed_calls_of_the_run(pool: asyncpg.Pool) -> None:
    rows = (
        LlmCallRow(trace_id="eval-run1-1", task="parse_query", model="m", ok=False),
        LlmCallRow(trace_id="eval-run1-2", task="parse_query", model="m", ok=True),
        LlmCallRow(trace_id="eval-run1-2", task="embed", model="m", ok=True),
        LlmCallRow(trace_id="eval-run1-3", task="embed", model="m", ok=False),
        LlmCallRow(trace_id="eval-run1-3", task="eval_judge", model="m", ok=False),
        LlmCallRow(trace_id="other", task="embed", model="m", ok=False),
    )
    for row in rows:
        await insert_llm_call(pool, row)
    rates = await call_rates(pool, ["eval-run1-1", "eval-run1-2", "eval-run1-3"])
    assert (rates.parse.failed, rates.parse.total) == (1, 2)
    assert (rates.embed.failed, rates.embed.total) == (1, 2)


async def test_call_rates_are_zero_for_unknown_traces(pool: asyncpg.Pool) -> None:
    rates = await call_rates(pool, ["eval-none-1"])
    assert rates.parse.total == 0
    assert rates.embed.total == 0


async def test_pre_run_check_reads_todays_spend(settings: Settings, pool: asyncpg.Pool) -> None:
    tight = settings.model_copy(update={"daily_budget_microusd": BUDGET})
    await ensure_budget_available(pool, tight)
    await insert_llm_call(
        pool, LlmCallRow(trace_id="t", task="embed", model="m", ok=True, cost_microusd=SPENT)
    )
    await ensure_budget_available(pool, tight)
    await insert_llm_call(
        pool, LlmCallRow(trace_id="t", task="embed", model="m", ok=True, cost_microusd=SPENT)
    )
    with pytest.raises(EvalFailure):
        await ensure_budget_available(pool, tight)
