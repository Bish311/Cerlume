import random

from app.core.errors import EvalFailure
from eval.schemas import QueryRow

MIN_REPLAY = 1


def replay_sample(rows: list[QueryRow], size: int, seed: int) -> list[QueryRow]:
    if not rows:
        raise EvalFailure("replay needs at least one query")
    if size < MIN_REPLAY:
        raise EvalFailure(f"replay size must be at least {MIN_REPLAY}")
    return random.Random(seed).choices(rows, k=size)
