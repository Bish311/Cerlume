from pathlib import Path

from pydantic import ValidationError

from app.core.errors import EvalFailure
from eval.queries_io import TEXT_ENCODING, write_atomic
from eval.schemas import EvalRun, QueryResult

RUN_SUFFIX = ".jsonl"


def run_path(runs_dir: Path, run_id: str) -> Path:
    return runs_dir / f"{run_id}{RUN_SUFFIX}"


def save_run(path: Path, run: EvalRun, results: list[QueryResult]) -> None:
    lines = [run.model_dump_json()]
    for result in results:
        lines.append(result.model_dump_json())
    write_atomic(path, "\n".join(lines) + "\n")


def load_run(path: Path) -> tuple[EvalRun, list[QueryResult]]:
    if not path.is_file():
        raise EvalFailure(f"{path} does not exist")
    lines = path.read_text(encoding=TEXT_ENCODING).splitlines()
    try:
        run = EvalRun.model_validate_json(lines[0])
        results: list[QueryResult] = []
        for line in lines[1:]:
            results.append(QueryResult.model_validate_json(line))
    except (ValidationError, IndexError) as error:
        raise EvalFailure(f"{path} is not a saved eval run") from error
    return run, results


def load_saved_rankings(paths: list[Path]) -> dict[str, dict[str, list[str]]]:
    grouped: dict[str, dict[str, list[str]]] = {}
    for path in paths:
        run, results = load_run(path)
        for result in results:
            grouped.setdefault(result.query_id, {})[run.run_id] = result.ranked
    return grouped
