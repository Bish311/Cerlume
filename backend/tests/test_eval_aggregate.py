import pytest

from app.core.errors import InvalidMetricInput
from eval.aggregate import apply_costs, cost_per_1k, summarize, summarize_run, total_degraded
from eval.schemas import TraceCost
from tests.eval_support import PRODUCT_A, PRODUCT_B, PRODUCT_C, query_result

EXPECTED_QUERIES = 3
SLICE_PARTS = 2
HALF = 0.5
COST_A = 1500
COST_B = 500
FAILED = 2


def test_summarize_scores_only_queries_with_relevant_items() -> None:
    results = [
        query_result("q1", [PRODUCT_A, PRODUCT_B], {PRODUCT_A: 2}),
        query_result("q2", [PRODUCT_B, PRODUCT_C], {PRODUCT_C: 1}),
        query_result("q3", [PRODUCT_A], {}),
    ]
    summary = summarize("attribute", results)
    assert summary.queries == EXPECTED_QUERIES
    assert summary.scored == EXPECTED_QUERIES - 1
    assert summary.recall.mean == 1.0
    assert summary.mrr.mean == pytest.approx((1.0 + HALF) / 2)


def test_summarize_counts_empty_result_lists_as_abstaining() -> None:
    results = [query_result("q1", [], {}, "no_answer"), query_result("q2", [PRODUCT_A], {})]
    summary = summarize("no_answer", results)
    assert summary.abstain_rate == HALF
    assert summary.scored == 0
    assert summary.recall.mean == 0.0


def test_summarize_reports_latency_percentiles() -> None:
    first = query_result("q1", [PRODUCT_A], {PRODUCT_A: 1})
    second = first.model_copy(update={"latency_ms": 300.0})
    summary = summarize("attribute", [first, second])
    assert summary.p50_ms == pytest.approx(200.0)
    assert summary.p95_ms == pytest.approx(290.0)


def test_summarize_run_groups_slices_in_fixed_order() -> None:
    results = [
        query_result("q1", [PRODUCT_A], {PRODUCT_A: 1}, "price"),
        query_result("q2", [PRODUCT_A], {PRODUCT_A: 1}, "attribute"),
        query_result("q3", [PRODUCT_A], {PRODUCT_A: 1}, "price"),
    ]
    overall, parts = summarize_run(results)
    assert overall.slice == "all"
    assert overall.queries == EXPECTED_QUERIES
    assert parts[0].slice == "attribute"
    assert parts[1].slice == "price"
    assert len(parts) == SLICE_PARTS


def test_summarize_is_deterministic() -> None:
    results = [query_result("q1", [PRODUCT_B, PRODUCT_A], {PRODUCT_A: 2, PRODUCT_C: 1})]
    assert summarize("attribute", results) == summarize("attribute", results)


def test_cost_per_1k_scales_the_mean_to_a_thousand_queries() -> None:
    assert cost_per_1k([COST_A, COST_B]) == (COST_A + COST_B) * 500
    assert cost_per_1k([]) == 0


def test_apply_costs_attaches_trace_costs_and_failures() -> None:
    results = [query_result("q1", [], {}), query_result("q2", [], {})]
    costs = {"eval-run-q1": TraceCost(cost_microusd=COST_A, failed_calls=FAILED)}
    updated = apply_costs(results, costs)
    assert updated[0].cost_microusd == COST_A
    assert updated[1].cost_microusd == 0
    assert total_degraded(updated) == FAILED


def test_summarize_rejects_a_slice_without_results() -> None:
    with pytest.raises(InvalidMetricInput):
        summarize("attribute", [])


def test_judged_share_counts_grade_zero_entries_as_judged() -> None:
    results = [
        query_result("q1", [PRODUCT_A, PRODUCT_B, PRODUCT_C], {PRODUCT_A: 2, PRODUCT_B: 0}),
        query_result("q2", [PRODUCT_A], {PRODUCT_A: 1}),
        query_result("q3", [PRODUCT_A], {}),
    ]
    summary = summarize("attribute", results)
    assert summary.judged == pytest.approx((2 / 3 + 1.0) / 2)


def test_judged_share_is_zero_without_scored_queries() -> None:
    assert summarize("no_answer", [query_result("q1", [PRODUCT_A], {})]).judged == 0.0
