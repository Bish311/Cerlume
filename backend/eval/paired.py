import argparse
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel

from app.core.errors import CerlumeError, InvalidMetricInput
from app.core.logging import get_logger
from eval.aggregate import RESULT_K, is_scored
from eval.cli import RESULTS_PATH, RUNS_DIR
from eval.metrics import ndcg_at_k
from eval.paired_rows import append_paired, paired_row
from eval.results_cells import degraded_cell
from eval.run_files import load_run, run_path
from eval.schemas import ALL_LABEL, QueryResult
from eval.stats import DEFAULT_ROUNDS, DEFAULT_SEED, bootstrap_ci

logger = get_logger(__name__)


class PairedResult(BaseModel):
    queries: int
    mean_diff: float
    low: float
    high: float


def paired_bootstrap(
    base: dict[str, float], cand: dict[str, float], iters: int, seed: int
) -> PairedResult:
    diffs: list[float] = []
    for query_id in sorted(base):
        if query_id in cand:
            diffs.append(cand[query_id] - base[query_id])
    if not diffs:
        raise InvalidMetricInput("runs share no scored queries")
    low, high = bootstrap_ci(diffs, seed, iters)
    return PairedResult(queries=len(diffs), mean_diff=sum(diffs) / len(diffs), low=low, high=high)


def ndcg_by_query(results: list[QueryResult], slice_name: str) -> dict[str, float]:
    scores: dict[str, float] = {}
    for result in results:
        in_slice = slice_name in (ALL_LABEL, result.slice)
        if in_slice and is_scored(result):
            scores[result.query_id] = ndcg_at_k(result.ranked, result.relevant, RESULT_K)
    return scores


def resolve(name: str, runs_dir: Path) -> Path:
    return Path(name) if Path(name).is_file() else run_path(runs_dir, name)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="paired")
    parser.add_argument("--base", required=True)
    parser.add_argument("--cand", required=True)
    parser.add_argument("--slice", default=ALL_LABEL)
    parser.add_argument("--iters", type=int, default=DEFAULT_ROUNDS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--results", type=Path, default=RESULTS_PATH)
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    args = parser.parse_args(argv)
    try:
        base_run, base_results = load_run(resolve(args.base, args.runs_dir))
        cand_run, cand_results = load_run(resolve(args.cand, args.runs_dir))
        base_scores = ndcg_by_query(base_results, args.slice)
        cand_scores = ndcg_by_query(cand_results, args.slice)
        found = paired_bootstrap(base_scores, cand_scores, args.iters, args.seed)
    except CerlumeError as error:
        logger.error("paired bootstrap aborted: %s", error)
        return 1
    interval = f"{found.mean_diff:+.3f} [{found.low:+.3f}, {found.high:+.3f}]"
    cells = [str(found.queries), interval, degraded_cell(cand_run), str(args.iters), str(args.seed)]
    append_paired(args.results, paired_row(base_run, cand_run, args.slice, cells))
    logger.info("%s vs %s on %s: %s", base_run.run_id, cand_run.run_id, args.slice, interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
