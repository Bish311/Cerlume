import argparse
from collections.abc import Sequence
from pathlib import Path

from app.core.errors import CerlumeError
from app.core.logging import get_logger
from eval.aggregate import summarize_run
from eval.cli import QUERIES_PATH, RESULTS_PATH, RUNS_DIR
from eval.queries_io import load_queries
from eval.results_table import append_rows, format_results_rows
from eval.run_files import load_run, run_path, save_run
from eval.schemas import EvalRun, QueryResult, QueryRow

LABELS_RESCORED = "judge-only, unverified, rescored"
RESCORED_SUFFIX = "-rescored"

logger = get_logger(__name__)


def rescore(
    run: EvalRun, results: list[QueryResult], rows: list[QueryRow]
) -> tuple[EvalRun, list[QueryResult]]:
    current: dict[str, dict[str, int]] = {}
    for row in rows:
        current[row.id] = row.relevant
    updated: list[QueryResult] = []
    for result in results:
        relevant = current.get(result.query_id, result.relevant)
        updated.append(result.model_copy(update={"relevant": relevant}))
    overall, parts = summarize_run(updated, run.overall.slice)
    changes = {
        "run_id": run.run_id + RESCORED_SUFFIX,
        "overall": overall,
        "slices": parts,
        "labels": LABELS_RESCORED,
    }
    return run.model_copy(update=changes), updated


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rescore")
    parser.add_argument("--run", required=True)
    parser.add_argument("--queries", type=Path, default=QUERIES_PATH)
    parser.add_argument("--results", type=Path, default=RESULTS_PATH)
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    args = parser.parse_args(argv)
    path = Path(args.run) if Path(args.run).is_file() else run_path(args.runs_dir, args.run)
    try:
        run, results = load_run(path)
        if run_path(args.runs_dir, run.run_id + RESCORED_SUFFIX).is_file():
            logger.warning("run %s was already rescored, nothing appended", run.run_id)
            return 0
        record, updated = rescore(run, results, load_queries(args.queries))
    except CerlumeError as error:
        logger.error("rescore aborted: %s", error)
        return 1
    save_run(run_path(args.runs_dir, record.run_id), record, updated)
    append_rows(args.results, format_results_rows(record))
    logger.info("rescored run %s as %s", run.run_id, record.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
