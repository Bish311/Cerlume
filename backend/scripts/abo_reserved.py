from pathlib import Path

from pydantic import BaseModel

from app.core.errors import NotFound

EVAL_QUERIES_PATH = Path(__file__).resolve().parents[1] / "eval" / "queries.jsonl"


class EvalRow(BaseModel):
    image_id: str | None = None


def reserved_ids(path: Path = EVAL_QUERIES_PATH) -> set[str]:
    if not path.is_file():
        raise NotFound(f"eval queries file {path} does not exist")
    found: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = EvalRow.model_validate_json(line)
        if row.image_id is not None:
            found.add(row.image_id)
    return found
