import pytest

from app.core.errors import EvalFailure
from eval.floor_sweep import candidate_floors, pick_floor, sweep
from eval.schemas import QueryResult
from tests.eval_support import PRODUCT_A, PRODUCT_B, PRODUCT_C, query_result

IMAGE_ONLY_ROWS = 2
HIGH = 0.8
MID = 0.4
LOW = 0.1


def image_result(query_id: str, ranked: list[str], scores: list[float], good: str) -> QueryResult:
    base = query_result(query_id, ranked, {good: 2}, "image")
    return base.model_copy(update={"scores": scores, "image_only": True})


def off_catalogue(query_id: str, scores: list[float]) -> QueryResult:
    ranked = [PRODUCT_A, PRODUCT_B, PRODUCT_C][: len(scores)]
    base = query_result(query_id, ranked, {}, "no_answer")
    return base.model_copy(update={"scores": scores, "image_only": True})


def sample() -> list[QueryResult]:
    return [
        image_result("i1", [PRODUCT_A, PRODUCT_B], [HIGH, LOW], PRODUCT_A),
        image_result("i2", [PRODUCT_A, PRODUCT_B], [MID, LOW], PRODUCT_A),
        off_catalogue("n1", [MID, LOW]),
        off_catalogue("n2", [LOW]),
        query_result("n3", [PRODUCT_A], {}, "no_answer"),
    ]


def test_candidate_floors_are_a_fixed_grid() -> None:
    floors = candidate_floors()
    assert floors[0] == 0.0
    assert floors == candidate_floors()
    assert floors == sorted(floors)


def test_sweep_applies_each_floor_to_saved_scores() -> None:
    points = sweep(sample(), [0.0, 0.2, 0.5, 0.9])
    recalls: list[float] = []
    precisions: list[float] = []
    for point in points:
        recalls.append(point.image_recall)
        precisions.append(point.no_answer_precision)
    assert recalls == [1.0, 1.0, 0.5, 0.0]
    assert precisions == [0.0, 0.5, 1.0, 1.0]


def test_only_image_only_no_answer_rows_count_for_precision() -> None:
    points = sweep(sample(), [0.0])
    assert points[0].no_answer_queries == IMAGE_ONLY_ROWS


def test_pick_floor_maximises_precision_within_ninety_percent_of_baseline() -> None:
    points = sweep(sample(), [0.0, 0.2, 0.5, 0.9])
    assert pick_floor(points, points[0].image_recall).floor == pytest.approx(0.2)


def test_pick_floor_prefers_the_lower_floor_on_ties() -> None:
    points = sweep(sample(), [0.0, 0.2, 0.3])
    assert pick_floor(points, points[0].image_recall).floor == pytest.approx(0.2)


def test_sweep_needs_image_and_no_answer_image_rows() -> None:
    with pytest.raises(EvalFailure):
        sweep([image_result("i1", [PRODUCT_A], [HIGH], PRODUCT_A)], [0.0])
    with pytest.raises(EvalFailure):
        sweep([off_catalogue("n1", [MID])], [0.0])


def test_pick_floor_rejects_floors_that_lose_too_much_recall() -> None:
    points = sweep(sample(), [0.0, 0.5, 0.9])
    assert pick_floor(points, points[0].image_recall).floor == pytest.approx(0.0)
