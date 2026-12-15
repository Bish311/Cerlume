from pathlib import Path

import pytest

from app.core.errors import InvalidMetricInput
from eval.paired import main, paired_bootstrap
from eval.run_files import run_path, save_run
from eval.schemas import QueryResult
from tests.eval_support import PRODUCT_A, PRODUCT_B, eval_run, query_result

ITERS = 200
SEED = 3
GAIN = 0.1
QUERY_IDS = ["q1", "q2", "q3", "q4"]
SCORES = {"q1": 0.2, "q2": 0.9, "q3": 0.5, "q4": 0.7}
BASE_ID = "base0001"
CAND_ID = "cand0001"
OVERLAP = 2


def test_identical_runs_give_zero_interval() -> None:
    result = paired_bootstrap(SCORES, dict(SCORES), ITERS, SEED)
    assert result.mean_diff == 0
    assert result.low == 0
    assert result.high == 0


def test_constant_gain_is_recovered() -> None:
    cand: dict[str, float] = {}
    for query_id, score in SCORES.items():
        cand[query_id] = score + GAIN
    result = paired_bootstrap(SCORES, cand, ITERS, SEED)
    assert result.mean_diff == pytest.approx(GAIN)
    assert result.low == pytest.approx(GAIN)
    assert result.high == pytest.approx(GAIN)


def test_only_shared_queries_count() -> None:
    base = {"q1": 0.5, "q2": 0.5, "q3": 0.0}
    cand = {"q2": 0.7, "q3": 0.9, "q9": 1.0}
    result = paired_bootstrap(base, cand, ITERS, SEED)
    assert result.queries == OVERLAP
    assert result.mean_diff == pytest.approx((0.2 + 0.9) / 2)


def test_no_shared_queries_is_rejected() -> None:
    with pytest.raises(InvalidMetricInput):
        paired_bootstrap({"q1": 0.5}, {"q2": 0.5}, ITERS, SEED)


def test_same_seed_gives_same_interval() -> None:
    cand = {"q1": 0.4, "q2": 0.8, "q3": 0.9, "q4": 0.1}
    first = paired_bootstrap(SCORES, cand, ITERS, SEED)
    assert paired_bootstrap(SCORES, cand, ITERS, SEED) == first


def save_pair(runs_dir: Path) -> None:
    base_hits = {"q1": [PRODUCT_A], "q2": [PRODUCT_B]}
    cand_hits = {"q1": [PRODUCT_A], "q2": [PRODUCT_A, PRODUCT_B]}
    for run_id, hits in ((BASE_ID, base_hits), (CAND_ID, cand_hits)):
        results: list[QueryResult] = []
        for query_id, ranked in hits.items():
            results.append(query_result(query_id, ranked, {PRODUCT_A: 2, PRODUCT_B: 1}))
        results.append(query_result("q3", [PRODUCT_A], {PRODUCT_A: 1}, "price"))
        run = eval_run().model_copy(update={"run_id": run_id})
        save_run(run_path(runs_dir, run_id), run, results)


def test_cli_appends_a_labelled_row_without_touching_runs(tmp_path: Path) -> None:
    save_pair(tmp_path)
    results = tmp_path / "results.md"
    argv = ["--base", BASE_ID, "--cand", CAND_ID, "--slice", "attribute"]
    argv += ["--runs-dir", str(tmp_path), "--results", str(results)]
    assert main(argv) == 0
    lines = results.read_text(encoding="utf-8").splitlines()
    assert lines[-1].startswith("| 2026-12-12 |")
    assert f"{BASE_ID}" in lines[-1]
    assert "attribute" in lines[-1]
    assert "judge-only, unverified" in lines[-1]


def test_cli_fails_on_missing_run(tmp_path: Path) -> None:
    argv = ["--base", "nope", "--cand", "nada", "--runs-dir", str(tmp_path)]
    argv += ["--results", str(tmp_path / "results.md")]
    assert main(argv) == 1
