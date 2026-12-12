from pathlib import Path

import asyncpg
import pytest

from app.core.errors import EvalFailure
from app.core.repo import LlmCallRow, insert_llm_call
from eval.queries_io import save_queries
from eval.repo import task_spend
from eval.rescore import LABELS_RESCORED, main, rescore
from eval.run_files import run_path, save_run
from eval.spend import check_ceiling, projected_microusd
from tests.eval_support import PRODUCT_A, PRODUCT_B, eval_run, query_result, query_row

PROBE_CALLS = 3
PROBE_COST = 9_000
PLANNED_CALLS = 90
CEILING = 300_000
UNDER = 250_000
OVER = 400_000


def test_rescoring_uses_the_current_labels_and_marks_the_row() -> None:
    results = [query_result("q1", [PRODUCT_A, PRODUCT_B], {PRODUCT_B: 1})]
    rows = [query_row("q1", relevant={PRODUCT_A: 2, PRODUCT_B: 0})]
    run, updated = rescore(eval_run(), results, rows)
    assert run.run_id == "abc12345-rescored"
    assert run.labels == LABELS_RESCORED
    assert updated[0].relevant == {PRODUCT_A: 2, PRODUCT_B: 0}
    assert run.overall.judged == 1.0
    assert run.overall.queries == 1


def test_rescoring_keeps_results_without_a_current_row() -> None:
    results = [query_result("q9", [PRODUCT_A], {PRODUCT_A: 1})]
    _, updated = rescore(eval_run(), results, [query_row("q1")])
    assert updated[0].relevant == {PRODUCT_A: 1}


def test_projection_scales_the_probe_average() -> None:
    assert projected_microusd(PROBE_COST, PROBE_CALLS, PLANNED_CALLS) == (
        PROBE_COST // PROBE_CALLS * PLANNED_CALLS
    )
    with pytest.raises(EvalFailure):
        projected_microusd(0, 0, PLANNED_CALLS)


def test_projection_refuses_a_probe_with_zero_cost() -> None:
    with pytest.raises(EvalFailure):
        projected_microusd(0, PROBE_CALLS, PLANNED_CALLS)


def test_ceiling_check_fails_over_the_limit() -> None:
    check_ceiling(UNDER, CEILING)
    with pytest.raises(EvalFailure):
        check_ceiling(OVER, CEILING)


async def test_task_spend_sums_one_task_under_a_trace_prefix(pool: asyncpg.Pool) -> None:
    rows = (
        LlmCallRow(
            trace_id="eval-judge-label-a-0",
            task="eval_judge",
            model="m",
            ok=True,
            cost_microusd=PROBE_COST,
        ),
        LlmCallRow(
            trace_id="eval-judge-label-a-1",
            task="eval_judge",
            model="m",
            ok=True,
            cost_microusd=PROBE_COST,
        ),
        LlmCallRow(
            trace_id="eval-judge-label-a-1", task="embed", model="m", ok=True, cost_microusd=5
        ),
        LlmCallRow(
            trace_id="eval-judge-label-a-2",
            task="eval_judge",
            model="m",
            ok=False,
            cost_microusd=PROBE_COST,
        ),
        LlmCallRow(trace_id="other", task="eval_judge", model="m", ok=True, cost_microusd=7),
    )
    for row in rows:
        await insert_llm_call(pool, row)
    assert await task_spend(pool, "eval_judge", "eval-judge-") == (2, 2 * PROBE_COST)
    assert await task_spend(pool, "eval_judge", "nothing-") == (0, 0)


def test_a_second_rescore_of_the_same_run_adds_no_row(tmp_path: Path) -> None:
    queries = tmp_path / "queries.jsonl"
    results = tmp_path / "results.md"
    save_queries(queries, [query_row("q1", relevant={PRODUCT_A: 2})])
    save_run(
        run_path(tmp_path, "abc12345"),
        eval_run(),
        [query_result("q1", [PRODUCT_A], {PRODUCT_A: 1})],
    )
    arguments = ["--run", "abc12345", "--queries", str(queries), "--results", str(results)]
    arguments += ["--runs-dir", str(tmp_path)]
    assert main(arguments) == 0
    first = results.read_text(encoding="utf-8")
    assert "rescored" in first
    assert main(arguments) == 0
    assert results.read_text(encoding="utf-8") == first
