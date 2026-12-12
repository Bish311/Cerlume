import math

import pytest

from app.core.errors import InvalidMetricInput
from eval import stats
from eval.metrics import bootstrap_ci, mrr, ndcg_at_k, percentile, recall_at_k

LARGE_K = 10
GRADES = {"a": 2, "b": 1}
SAMPLE = [0.2, 0.4, 0.6, 0.8, 1.0, 0.0, 0.5]
SMALL_ROUNDS = 200
OTHER_SEED = 99
CONSTANT = 0.5
CONSTANT_LENGTH = 6
NDCG_SWAPPED = 0.7967
NDCG_TOLERANCE = 1e-4
PERCENTILE_VALUES = [1.0, 2.0, 3.0, 4.0]
MEDIAN_OF_FOUR = 2.5
QUARTILE_OF_FOUR = 1.75
HALF = 0.5
MAX_VALUE = 4.0
SINGLE = 3.0
P_TOO_HIGH = 100.5
P_TOO_LOW = -1.0


def test_recall_counts_relevant_found_in_top_k() -> None:
    assert recall_at_k(["a", "x", "b"], {"a": 1, "b": 2}, 2) == HALF


def test_recall_ignores_grade_zero_and_negative_entries() -> None:
    assert recall_at_k(["a", "z", "n"], {"a": 1, "z": 0, "n": -1}, LARGE_K) == 1.0


def test_recall_counts_duplicates_once() -> None:
    assert recall_at_k(["a", "a", "b"], {"a": 1, "b": 1}, 2) == 1.0
    assert recall_at_k(["a", "a", "a"], {"a": 1, "b": 1}, LARGE_K) == HALF


def test_ndcg_perfect_order_is_one() -> None:
    assert ndcg_at_k(["a", "b"], GRADES, LARGE_K) == 1.0


def test_ndcg_swapped_order_matches_reference() -> None:
    assert ndcg_at_k(["b", "a"], GRADES, LARGE_K) == pytest.approx(NDCG_SWAPPED, abs=NDCG_TOLERANCE)


def test_ndcg_swapped_order_matches_formula() -> None:
    dcg = (2**1 - 1) / math.log2(2) + (2**2 - 1) / math.log2(3)
    ideal = (2**2 - 1) / math.log2(2) + (2**1 - 1) / math.log2(3)
    assert ndcg_at_k(["b", "a"], GRADES, LARGE_K) == pytest.approx(dcg / ideal)


def test_ndcg_cuts_off_at_k() -> None:
    assert ndcg_at_k(["x", "a"], {"a": 1}, 1) == 0.0


def test_ndcg_counts_duplicates_once() -> None:
    assert ndcg_at_k(["a", "a", "b"], GRADES, LARGE_K) == 1.0


def test_mrr_uses_first_relevant_rank() -> None:
    assert mrr(["x", "a"], {"a": 1}) == HALF


def test_mrr_skips_grade_zero_entries() -> None:
    assert mrr(["z", "a"], {"z": 0, "a": 1}) == HALF


def test_mrr_counts_duplicates_once() -> None:
    assert mrr(["x", "x", "a"], {"a": 1}) == HALF


def test_no_relevant_items_gives_zero_everywhere() -> None:
    assert recall_at_k(["a"], {}, LARGE_K) == 0.0
    assert ndcg_at_k(["a"], {}, LARGE_K) == 0.0
    assert mrr(["a"], {}) == 0.0
    assert recall_at_k(["a"], {"a": 0}, LARGE_K) == 0.0
    assert ndcg_at_k(["a"], {"a": 0}, LARGE_K) == 0.0
    assert mrr(["a"], {"a": 0}) == 0.0


def test_non_positive_k_is_rejected() -> None:
    with pytest.raises(InvalidMetricInput):
        recall_at_k(["a"], {"a": 1}, 0)
    with pytest.raises(InvalidMetricInput):
        ndcg_at_k(["a"], {"a": 1}, -1)


def test_percentile_interpolates_linearly() -> None:
    assert percentile(PERCENTILE_VALUES, 0) == 1.0
    assert percentile(PERCENTILE_VALUES, 100) == MAX_VALUE
    assert percentile(PERCENTILE_VALUES, 50) == MEDIAN_OF_FOUR
    assert percentile(PERCENTILE_VALUES, 25) == pytest.approx(QUARTILE_OF_FOUR)


def test_percentile_sorts_input_and_handles_single_value() -> None:
    assert percentile([4.0, 1.0, 3.0, 2.0], 50) == MEDIAN_OF_FOUR
    assert percentile([SINGLE], 97.5) == SINGLE


def test_percentile_rejects_empty_and_out_of_range() -> None:
    with pytest.raises(InvalidMetricInput):
        percentile([], 50)
    with pytest.raises(InvalidMetricInput):
        percentile([1.0], P_TOO_HIGH)
    with pytest.raises(InvalidMetricInput):
        percentile([1.0], P_TOO_LOW)


def test_percentile_rejects_nan() -> None:
    with pytest.raises(InvalidMetricInput):
        percentile([1.0], math.nan)


def test_metrics_reexports_stats_helpers() -> None:
    assert percentile is stats.percentile
    assert bootstrap_ci is stats.bootstrap_ci


def test_bootstrap_same_seed_same_result() -> None:
    assert bootstrap_ci(SAMPLE) == bootstrap_ci(SAMPLE)
    assert bootstrap_ci(SAMPLE, seed=OTHER_SEED, rounds=SMALL_ROUNDS) == bootstrap_ci(
        SAMPLE, seed=OTHER_SEED, rounds=SMALL_ROUNDS
    )


def test_bootstrap_different_seed_changes_result() -> None:
    assert bootstrap_ci(SAMPLE) != bootstrap_ci(SAMPLE, seed=OTHER_SEED)


def test_bootstrap_interval_brackets_the_mean() -> None:
    lower, upper = bootstrap_ci(SAMPLE)
    mean = sum(SAMPLE) / len(SAMPLE)
    assert lower <= mean <= upper


def test_bootstrap_constant_values_collapse() -> None:
    lower, upper = bootstrap_ci([CONSTANT] * CONSTANT_LENGTH)
    assert lower == pytest.approx(CONSTANT)
    assert upper == pytest.approx(CONSTANT)


def test_bootstrap_rejects_empty_input() -> None:
    with pytest.raises(InvalidMetricInput):
        bootstrap_ci([])
