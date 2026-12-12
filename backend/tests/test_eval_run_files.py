from pathlib import Path

import pytest

from app.core.errors import EvalFailure
from eval.run_files import load_run, run_path, save_run
from tests.eval_support import PRODUCT_A, eval_run, query_result


def test_run_files_round_trip_scores_and_rankings(tmp_path: Path) -> None:
    path = run_path(tmp_path, "abc12345")
    result = query_result("q1", [PRODUCT_A], {PRODUCT_A: 1}).model_copy(update={"scores": [0.5]})
    save_run(path, eval_run(), [result])
    loaded_run, loaded = load_run(path)
    assert path.name == "abc12345.jsonl"
    assert loaded_run == eval_run()
    assert loaded == [result]


def test_unreadable_run_files_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bad.jsonl"
    path.write_text("not json\n", encoding="utf-8")
    with pytest.raises(EvalFailure):
        load_run(path)
    with pytest.raises(EvalFailure):
        load_run(tmp_path / "missing.jsonl")
