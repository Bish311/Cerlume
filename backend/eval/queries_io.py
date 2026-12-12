from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from app.core.errors import EvalFailure
from eval.schemas import QueryRow

TEXT_ENCODING = "utf-8"
PARTIAL_SUFFIX = ".part"


def load_queries(path: Path) -> list[QueryRow]:
    if not path.is_file():
        raise EvalFailure(f"{path} does not exist, run build_queries first")
    rows: list[QueryRow] = []
    for number, line in enumerate(path.read_text(encoding=TEXT_ENCODING).splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(QueryRow.model_validate_json(line))
        except ValidationError as error:
            raise EvalFailure(f"{path} line {number} is not a query row") from error
    return rows


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{uuid4().hex}{PARTIAL_SUFFIX}")
    partial.write_text(text, encoding=TEXT_ENCODING, newline="")
    partial.replace(path)


def save_queries(path: Path, rows: list[QueryRow]) -> None:
    lines: list[str] = []
    for row in rows:
        lines.append(row.model_dump_json(exclude_none=True))
    write_atomic(path, "\n".join(lines) + "\n")
