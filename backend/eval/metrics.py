import math
import random

from app.core.errors import InvalidMetricInput

MIN_RELEVANT_GRADE = 1
MIN_K = 1
MIN_PERCENT = 0.0
MAX_PERCENT = 100.0
CI_LOWER_PCT = 2.5
CI_UPPER_PCT = 97.5
DEFAULT_SEED = 7
DEFAULT_ROUNDS = 1000
MIN_ROUNDS = 1
FIRST_RANK = 1
DISCOUNT_BASE_OFFSET = 1


def check_k(k: int) -> None:
    if k < MIN_K:
        raise InvalidMetricInput(f"k must be at least {MIN_K}")


def top_unique(ranked: list[str], k: int) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for item_id in ranked:
        if item_id in seen:
            continue
        seen.add(item_id)
        unique.append(item_id)
    return unique[:k]


def relevant_grades(relevant: dict[str, int]) -> dict[str, int]:
    graded: dict[str, int] = {}
    for item_id, grade in relevant.items():
        if grade >= MIN_RELEVANT_GRADE:
            graded[item_id] = grade
    return graded


def dcg(grades: list[int]) -> float:
    total = 0.0
    for index, grade in enumerate(grades):
        total += (2**grade - 1) / math.log2(index + DISCOUNT_BASE_OFFSET + FIRST_RANK)
    return total


def recall_at_k(ranked: list[str], relevant: dict[str, int], k: int) -> float:
    check_k(k)
    graded = relevant_grades(relevant)
    if not graded:
        return 0.0
    found = 0
    for item_id in top_unique(ranked, k):
        if item_id in graded:
            found += 1
    return found / len(graded)


def ndcg_at_k(ranked: list[str], relevant: dict[str, int], k: int) -> float:
    check_k(k)
    graded = relevant_grades(relevant)
    gains: list[int] = []
    for item_id in top_unique(ranked, k):
        gains.append(graded.get(item_id, 0))
    ideal = sorted(graded.values(), reverse=True)[:k]
    ideal_dcg = dcg(ideal)
    if ideal_dcg == 0.0:
        return 0.0
    return dcg(gains) / ideal_dcg


def mrr(ranked: list[str], relevant: dict[str, int]) -> float:
    graded = relevant_grades(relevant)
    rank = FIRST_RANK
    for item_id in top_unique(ranked, len(ranked)):
        if item_id in graded:
            return 1 / rank
        rank += 1
    return 0.0


def percentile(values: list[float], p: float) -> float:
    if not values:
        raise InvalidMetricInput("percentile needs at least one value")
    if p < MIN_PERCENT or p > MAX_PERCENT:
        raise InvalidMetricInput(f"p must be within {MIN_PERCENT} and {MAX_PERCENT}")
    ordered = sorted(values)
    position = p / MAX_PERCENT * (len(ordered) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def bootstrap_ci(
    per_query: list[float], seed: int = DEFAULT_SEED, rounds: int = DEFAULT_ROUNDS
) -> tuple[float, float]:
    if not per_query:
        raise InvalidMetricInput("bootstrap needs at least one value")
    if rounds < MIN_ROUNDS:
        raise InvalidMetricInput(f"rounds must be at least {MIN_ROUNDS}")
    rng = random.Random(seed)
    size = len(per_query)
    means: list[float] = []
    for _ in range(rounds):
        total = 0.0
        for _ in range(size):
            total += per_query[rng.randrange(size)]
        means.append(total / size)
    return percentile(means, CI_LOWER_PCT), percentile(means, CI_UPPER_PCT)
