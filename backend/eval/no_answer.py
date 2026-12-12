import random

from app.core.errors import EvalFailure
from app.ingestion.vocab import OTHER
from eval.schemas import QueryRow
from eval.templates import Combo, attribute_text, make_row

NO_ANSWER_SALT = 17


def axis_values(existing: set[Combo], axis: int) -> list[str]:
    values: set[str] = set()
    for combo in existing:
        if combo[axis] != OTHER:
            values.add(combo[axis])
    return sorted(values)


def absent_combos(existing: set[Combo], count: int, seed: int) -> list[Combo]:
    absent: list[Combo] = []
    for category in axis_values(existing, 0):
        for colour in axis_values(existing, 1):
            for material in axis_values(existing, 2):
                if (category, colour, material) not in existing:
                    absent.append((category, colour, material))
    if len(absent) < count:
        raise EvalFailure(f"only {len(absent)} attribute combinations match no product")
    random.Random(seed + NO_ANSWER_SALT).shuffle(absent)
    return absent[:count]


def no_answer_rows(existing: set[Combo], count: int, seed: int) -> list[QueryRow]:
    rows: list[QueryRow] = []
    for index, combo in enumerate(absent_combos(existing, count, seed)):
        rows.append(make_row("no_answer", index, attribute_text(combo), {}))
    return rows
