import argparse
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import CerlumeError, EvalFailure
from app.core.logging import get_logger
from eval.aggregate import is_scored
from eval.cli import RUNS_DIR
from eval.metrics import recall_at_k
from eval.run_files import load_run, run_path
from eval.schemas import SLICE_IMAGE, SLICE_NO_ANSWER, QueryResult

FLOOR_STEP = 0.05
FLOOR_COUNT = 15
RECALL_KEEP = 0.9
RESULT_K = 10
UNFLOORED = -math.inf

logger = get_logger(__name__)


@dataclass(frozen=True)
class FloorPoint:
    floor: float
    image_recall: float
    no_answer_precision: float
    no_answer_queries: int


def candidate_floors() -> list[float]:
    floors: list[float] = []
    for step in range(FLOOR_COUNT):
        floors.append(round(step * FLOOR_STEP, 2))
    return floors


def kept_ids(result: QueryResult, floor: float) -> list[str]:
    kept: list[str] = []
    for product_id, score in zip(result.ranked, result.scores, strict=False):
        if score >= floor:
            kept.append(product_id)
    return kept


def image_recall(rows: list[QueryResult], floor: float) -> float:
    total = 0.0
    for row in rows:
        total += recall_at_k(kept_ids(row, floor), row.relevant, RESULT_K)
    return total / len(rows)


def sweep(results: list[QueryResult], floors: list[float]) -> list[FloorPoint]:
    images: list[QueryResult] = []
    absent: list[QueryResult] = []
    for result in results:
        if result.slice == SLICE_IMAGE and is_scored(result):
            images.append(result)
        if result.slice == SLICE_NO_ANSWER and result.image_only:
            absent.append(result)
    if not images or not absent:
        raise EvalFailure("the run needs image rows and image-only no_answer rows")
    points: list[FloorPoint] = []
    for floor in floors:
        empty = 0
        for row in absent:
            if not kept_ids(row, floor):
                empty += 1
        points.append(
            FloorPoint(floor, image_recall(images, floor), empty / len(absent), len(absent))
        )
    return points


def pick_floor(points: list[FloorPoint], baseline_recall: float) -> FloorPoint:
    best = points[0]
    for point in points:
        if point.image_recall < baseline_recall * RECALL_KEEP:
            continue
        better = point.no_answer_precision > best.no_answer_precision
        tied = point.no_answer_precision == best.no_answer_precision
        if better or (tied and point.image_recall > best.image_recall):
            best = point
    return best


def report(path: Path) -> FloorPoint:
    _, results = load_run(path)
    baseline = sweep(results, [UNFLOORED])[0].image_recall
    points = sweep(results, candidate_floors())
    for point in points:
        logger.info(
            "floor %.2f image recall@10 %.3f no_answer precision %.3f (n=%d)",
            point.floor,
            point.image_recall,
            point.no_answer_precision,
            point.no_answer_queries,
        )
    chosen = pick_floor(points, baseline)
    logger.info("pick floor %.2f", chosen.floor)
    return chosen


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="floor_sweep")
    parser.add_argument("--run", required=True)
    args = parser.parse_args(argv)
    path = Path(args.run) if Path(args.run).is_file() else run_path(RUNS_DIR, args.run)
    try:
        report(path)
    except CerlumeError as error:
        logger.error("sweep aborted: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
