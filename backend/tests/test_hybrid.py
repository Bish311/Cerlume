from uuid import UUID, uuid4

import pytest

from app.search.hybrid import (
    CANDIDATES_PER_LEG,
    IMAGE_ONLY_MIN_SIMILARITY,
    MIN_RESULTS_BEFORE_RELAX,
    RELAX_ORDER,
    RESULT_LIMIT,
    RRF_K,
    rrf_merge,
)

A = UUID("00000000-0000-4000-8000-00000000000a")
B = UUID("00000000-0000-4000-8000-00000000000b")
C = UUID("00000000-0000-4000-8000-00000000000c")
FIRST_RANK = 1
SECOND_RANK = 2
TOP_TWO = 2
EXPECTED_K = 60
EXPECTED_CANDIDATES = 50
EXPECTED_LIMIT = 20
EXPECTED_RELAX = 5
EXPECTED_IMAGE_FLOOR = 0.60
BULK = 30


def ranked_ids(merged: list[tuple[UUID, float]]) -> list[UUID]:
    ids: list[UUID] = []
    for item in merged:
        ids.append(item[0])
    return ids


def test_constants_match_the_brief() -> None:
    assert RRF_K == EXPECTED_K
    assert CANDIDATES_PER_LEG == EXPECTED_CANDIDATES
    assert RESULT_LIMIT == EXPECTED_LIMIT
    assert MIN_RESULTS_BEFORE_RELAX == EXPECTED_RELAX
    assert IMAGE_ONLY_MIN_SIMILARITY == EXPECTED_IMAGE_FLOOR
    assert RELAX_ORDER == ("style", "shape", "material", "colour", "category")


def test_rrf_orders_by_summed_reciprocal_rank() -> None:
    merged = rrf_merge([[A, B, C], [C, A]])
    ids = ranked_ids(merged)
    scores = dict(merged)
    assert ids == [A, C, B]
    assert scores[A] == pytest.approx(1 / (RRF_K + FIRST_RANK) + 1 / (RRF_K + SECOND_RANK))
    assert scores[B] == pytest.approx(1 / (RRF_K + SECOND_RANK))


def test_rrf_ties_keep_first_appearance() -> None:
    assert ranked_ids(rrf_merge([[B, A], [A, B]])) == [B, A]


def test_rrf_respects_limit_and_handles_empty() -> None:
    assert len(rrf_merge([[A, B, C]], limit=TOP_TWO)) == TOP_TWO
    assert rrf_merge([]) == []
    assert rrf_merge([[], []]) == []


def test_rrf_default_limit_caps_results() -> None:
    ids: list[UUID] = []
    for _ in range(RESULT_LIMIT + BULK):
        ids.append(uuid4())
    assert len(rrf_merge([ids])) == RESULT_LIMIT


def test_rrf_counts_a_repeated_id_once_per_ranking() -> None:
    merged = rrf_merge([[A, A, B]])
    assert ranked_ids(merged) == [A, B]
    assert dict(merged)[A] == pytest.approx(1 / (RRF_K + FIRST_RANK))
    assert dict(merged)[B] == pytest.approx(1 / (RRF_K + SECOND_RANK))
