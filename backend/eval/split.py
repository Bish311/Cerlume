import random

from eval.schemas import SLICES, QueryRow, QuerySplit

SPLIT_ORDER: tuple[QuerySplit, ...] = ("dev", "test")


def assign_splits(rows: list[QueryRow], seed: int) -> list[QueryRow]:
    rng = random.Random(seed)
    by_slice: dict[str, list[QueryRow]] = {}
    for row in rows:
        by_slice.setdefault(row.slice, []).append(row)
    assigned: list[QueryRow] = []
    turn = 0
    for name in SLICES:
        group = by_slice.get(name, [])
        rng.shuffle(group)
        for row in group:
            assigned.append(row.model_copy(update={"split": SPLIT_ORDER[turn % len(SPLIT_ORDER)]}))
            turn += 1
    return assigned


def rows_in_split(rows: list[QueryRow], split: QuerySplit) -> list[QueryRow]:
    chosen: list[QueryRow] = []
    for row in rows:
        if row.split == split:
            chosen.append(row)
    return chosen
