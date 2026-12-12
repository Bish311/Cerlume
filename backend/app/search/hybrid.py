from operator import itemgetter
from uuid import UUID

from app.search.schemas import SoftField

RRF_K = 60
CANDIDATES_PER_LEG = 50
RESULT_LIMIT = 20
MIN_RESULTS_BEFORE_RELAX = 5
IMAGE_ONLY_MIN_SIMILARITY = 0.60
RELAX_ORDER: tuple[SoftField, ...] = ("style", "shape", "material", "colour", "category")


def rrf_merge(
    rankings: list[list[UUID]], k: int = RRF_K, limit: int = RESULT_LIMIT
) -> list[tuple[UUID, float]]:
    scores: dict[UUID, float] = {}
    for ranking in rankings:
        for position, id in enumerate(dict.fromkeys(ranking), start=1):
            scores[id] = scores.get(id, 0.0) + 1 / (k + position)
    ordered = sorted(scores.items(), key=itemgetter(1), reverse=True)
    return ordered[:limit]
