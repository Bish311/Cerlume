import hashlib
import json
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from app.core.errors import EvalFailure
from eval.queries_io import TEXT_ENCODING, write_atomic
from eval.schemas import MAX_GRADE, MIN_GRADE

KEY_JOINER = "|"
GRADES_ADAPTER = TypeAdapter(dict[str, int])


def text_digest(query_text: str) -> str:
    return hashlib.sha256(query_text.encode(TEXT_ENCODING)).hexdigest()


def grade_key(query_text: str, product_id: str, prompt_version: str, model: str) -> str:
    return KEY_JOINER.join([text_digest(query_text), product_id, prompt_version, model])


def read_grades(path: Path) -> dict[str, int]:
    if not path.is_file():
        return {}
    try:
        grades = GRADES_ADAPTER.validate_json(path.read_text(encoding=TEXT_ENCODING))
    except ValidationError as error:
        raise EvalFailure(f"{path} is not a grade cache") from error
    for grade in grades.values():
        if not MIN_GRADE <= grade <= MAX_GRADE:
            raise EvalFailure(f"{path} holds a grade outside {MIN_GRADE}..{MAX_GRADE}")
    return grades


class GradeCache:
    def __init__(self, path: Path, prompt_version: str, model: str) -> None:
        self._path = path
        self._prompt_version = prompt_version
        self._model = model
        self._grades = read_grades(path)

    def get(self, query_text: str, product_id: str) -> int | None:
        return self._grades.get(
            grade_key(query_text, product_id, self._prompt_version, self._model)
        )

    def put(self, query_text: str, product_id: str, grade: int) -> None:
        key = grade_key(query_text, product_id, self._prompt_version, self._model)
        self._grades[key] = grade

    def save(self) -> None:
        write_atomic(self._path, json.dumps(self._grades, indent=1, sort_keys=True) + "\n")
