from pathlib import Path

from app.core.errors import EvalFailure
from eval.queries_io import save_queries
from eval.schemas import QueryRow

PARTIAL_SUFFIX = ".part"


def partial_path(path: Path) -> Path:
    return path.with_name(path.name + PARTIAL_SUFFIX)


def check_target(path: Path, force: bool) -> None:
    if path.exists() and not force:
        raise EvalFailure(f"{path} already exists, pass --force to replace it")


def publish_queries(path: Path, partial: Path, rows: list[QueryRow]) -> None:
    save_queries(path, rows)
    partial.unlink(missing_ok=True)
