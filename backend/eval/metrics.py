import math

from app.core.errors import InvalidMetricInput
from eval.stats import bootstrap_ci, percentile

__all__ = ["bootstrap_ci", "mrr", "ndcg_at_k", "percentile", "recall_at_k"]

MIN_RELEVANT_GRADE = 1
MIN_K = 1
FIRST_RANK = 1
RANK_OFFSET = 2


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
        total += (2**grade - 1) / math.log2(index + RANK_OFFSET)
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
