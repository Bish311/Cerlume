import hashlib
from pathlib import Path

import pytest

from app.core.errors import EvalFailure
from eval.grade_cache import GradeCache, grade_key, read_grades
from eval.pooling import POOL_DEPTH, pool_candidates
from eval.queries_io import load_queries, save_queries
from eval.replay import replay_sample
from eval.schemas import SLICES, QueryRow
from eval.split import assign_splits, rows_in_split
from tests.eval_support import PRODUCT_A, PRODUCT_B, PRODUCT_C, query_row

SEED = 5
OTHER_SEED = 6
PER_SLICE = 7
REPLAY_SIZE = 40
MODEL = "judge-model"
TOP_GRADE = 2
VERSION = "judge-v1"


def sample_rows() -> list[QueryRow]:
    rows: list[QueryRow] = []
    for name in SLICES:
        for index in range(PER_SLICE):
            rows.append(query_row(f"{name}-{index}", name))
    return rows


def test_split_is_deterministic_and_balanced() -> None:
    first = assign_splits(sample_rows(), SEED)
    assert first == assign_splits(sample_rows(), SEED)
    assert first != assign_splits(sample_rows(), OTHER_SEED)
    dev = rows_in_split(first, "dev")
    test = rows_in_split(first, "test")
    assert abs(len(dev) - len(test)) <= 1
    assert len(dev) + len(test) == len(SLICES) * PER_SLICE


def test_split_keeps_every_slice_on_both_sides() -> None:
    rows = assign_splits(sample_rows(), SEED)
    for name in SLICES:
        splits: set[str] = set()
        for row in rows:
            if row.slice == name:
                splits.add(row.split)
        assert splits == {"dev", "test"}


def test_replay_sample_is_seeded_and_repeats_queries() -> None:
    rows = sample_rows()[:10]
    first = replay_sample(rows, REPLAY_SIZE, SEED)
    assert first == replay_sample(rows, REPLAY_SIZE, SEED)
    assert len(first) == REPLAY_SIZE
    ids: set[str] = set()
    for row in first:
        ids.add(row.id)
    assert len(ids) < REPLAY_SIZE


def test_replay_sample_rejects_empty_input_and_size() -> None:
    with pytest.raises(EvalFailure):
        replay_sample([], 5, SEED)
    with pytest.raises(EvalFailure):
        replay_sample(sample_rows(), 0, SEED)


def test_pooling_unions_top_ten_of_every_config_once() -> None:
    first: list[str] = []
    for index in range(POOL_DEPTH + 3):
        first.append(f"a{index}")
    second = ["a1", "b0", "b1"]
    pooled = pool_candidates({"hybrid": first, "vector_only": second}, [PRODUCT_A, "b0"])
    expected = set(first[:POOL_DEPTH])
    expected.update(["b0", "b1", PRODUCT_A])
    assert pooled == sorted(expected)
    assert "a10" not in pooled


def test_grade_key_joins_all_parts() -> None:
    digest = hashlib.sha256(b"black lamp").hexdigest()
    assert grade_key("black lamp", PRODUCT_A, VERSION, MODEL) == (
        f"{digest}|{PRODUCT_A}|{VERSION}|{MODEL}"
    )


def test_grade_cache_round_trips_and_leaves_no_partial_file(tmp_path: Path) -> None:
    path = tmp_path / "data" / "grades.json"
    cache = GradeCache(path, VERSION, MODEL)
    assert cache.get("black lamp", PRODUCT_A) is None
    cache.put("black lamp", PRODUCT_A, 2)
    cache.put("black lamp", PRODUCT_B, 0)
    cache.save()
    reloaded = GradeCache(path, VERSION, MODEL)
    assert reloaded.get("black lamp", PRODUCT_A) == TOP_GRADE
    assert reloaded.get("black lamp", PRODUCT_B) == 0
    assert len(list(path.parent.iterdir())) == 1


def test_grade_cache_misses_when_version_or_model_changes(tmp_path: Path) -> None:
    path = tmp_path / "grades.json"
    cache = GradeCache(path, VERSION, MODEL)
    cache.put("black lamp", PRODUCT_A, 1)
    cache.save()
    assert GradeCache(path, "judge-v2", MODEL).get("black lamp", PRODUCT_A) is None
    assert GradeCache(path, VERSION, "other-model").get("black lamp", PRODUCT_A) is None


def test_grade_cache_misses_when_the_query_text_changes(tmp_path: Path) -> None:
    path = tmp_path / "grades.json"
    cache = GradeCache(path, VERSION, MODEL)
    cache.put("black lamp", PRODUCT_A, 1)
    assert cache.get("black lamp", PRODUCT_A) == 1
    assert cache.get("white lamp", PRODUCT_A) is None


def test_read_grades_rejects_bad_files(tmp_path: Path) -> None:
    path = tmp_path / "grades.json"
    path.write_text('{"k": 5}', encoding="utf-8")
    with pytest.raises(EvalFailure):
        read_grades(path)
    path.write_text("[1]", encoding="utf-8")
    with pytest.raises(EvalFailure):
        read_grades(path)
    assert read_grades(tmp_path / "missing.json") == {}


def test_queries_round_trip_and_reject_bad_lines(tmp_path: Path) -> None:
    path = tmp_path / "queries.jsonl"
    rows = [
        query_row("black lamp", relevant={PRODUCT_A: 2}),
        query_row("q2", "image", image_product_id=PRODUCT_C, image_id="img1"),
    ]
    save_queries(path, rows)
    assert load_queries(path) == rows
    path.write_text('{"id": "x"}\n', encoding="utf-8")
    with pytest.raises(EvalFailure):
        load_queries(path)
    with pytest.raises(EvalFailure):
        load_queries(tmp_path / "missing.jsonl")
