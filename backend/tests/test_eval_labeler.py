from pathlib import Path

import asyncpg

from app.core.config import Settings
from app.core.deps import AppDeps
from eval.grade_cache import GradeCache
from eval.judge import JUDGE_TASK, PROMPT_VERSION
from eval.labeler import (
    base_relevant,
    judge_text,
    label_pool,
    merge_relevant,
    product_facts,
    text_sha,
)
from tests.api_support import api_client
from tests.eval_support import (
    PRODUCT_A,
    PRODUCT_B,
    PRODUCT_C,
    RecordingLlm,
    catalog_product,
    judged,
    query_row,
)

MODEL = "test/judge"


def test_merge_overrides_seeds_with_judge_grades_and_keeps_unpooled_history() -> None:
    merged = merge_relevant(
        [PRODUCT_A, PRODUCT_B],
        {PRODUCT_A: 0, PRODUCT_B: 1},
        {PRODUCT_A: 2, PRODUCT_C: 1},
        keep_existing=False,
    )
    assert merged == {PRODUCT_A: 0, PRODUCT_B: 1, PRODUCT_C: 1}


def test_merge_leaves_ungraded_seeds_and_skips_ungraded_others() -> None:
    merged = merge_relevant(
        [PRODUCT_A, PRODUCT_B, PRODUCT_C], {PRODUCT_A: 1}, {PRODUCT_B: 2}, keep_existing=False
    )
    assert merged == {PRODUCT_A: 1, PRODUCT_B: 2}


def test_text_queries_are_judged_as_written() -> None:
    row = query_row("q1", query="black metal lamp")
    assert judge_text(row, None) == "black metal lamp"


def test_image_queries_are_judged_against_the_source_product_facts() -> None:
    source = catalog_product(PRODUCT_A, "Bish1 Oak Lamp")
    image = query_row("q2", "image", query="Bish1 Oak Lamp", image_product_id=PRODUCT_A)
    both = query_row("q3", "image_text", query="black lamp", image_product_id=PRODUCT_A)
    assert judge_text(image, source).startswith("a photo of this product: Bish1 Oak Lamp")
    assert judge_text(both, source).startswith("black lamp, shown with a photo of")
    assert product_facts(source) == "Bish1 Oak Lamp; Bishwayan2 Works; lamp; black; metal"


async def labelled(
    deps: AppDeps, cache: GradeCache, llm: RecordingLlm, text: str = "lamp"
) -> tuple[dict[str, int], list[str]]:
    deps = AppDeps(deps.pool, llm, deps.storage, deps.settings, deps.limiter, deps.cache)
    products = [catalog_product(PRODUCT_A), catalog_product(PRODUCT_B)]
    result = await label_pool(deps, cache, text, products)
    return result.grades, result.missing


async def test_cached_grades_are_not_judged_again_and_new_ones_are_saved(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    path = tmp_path / "grades.json"
    async with api_client(settings, pool, RecordingLlm({})) as api:
        first = RecordingLlm({JUDGE_TASK: [judged(("c1", 2), ("c2", 1))]})
        cache = GradeCache(path, PROMPT_VERSION, settings.judge_model)
        assert await labelled(api.deps, cache, first) == ({PRODUCT_A: 2, PRODUCT_B: 1}, [])
        second = RecordingLlm({})
        reloaded = GradeCache(path, PROMPT_VERSION, settings.judge_model)
        assert await labelled(api.deps, reloaded, second) == ({PRODUCT_A: 2, PRODUCT_B: 1}, [])
        assert second.requests == []


async def test_only_uncached_pairs_are_sent_to_the_judge(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    cache.put("lamp", PRODUCT_A, 2)
    async with api_client(settings, pool, RecordingLlm({})) as api:
        llm = RecordingLlm({JUDGE_TASK: [judged(("c1", 0))]})
        grades, missing = await labelled(api.deps, cache, llm)
    assert grades == {PRODUCT_A: 2, PRODUCT_B: 0}
    assert missing == []
    assert str(llm.requests[0].messages[1]["content"]).count("<candidate ") == 1


async def test_changed_query_text_is_judged_again(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    async with api_client(settings, pool, RecordingLlm({})) as api:
        first = RecordingLlm({JUDGE_TASK: [judged(("c1", 2), ("c2", 1))]})
        await labelled(api.deps, cache, first)
        again = RecordingLlm({JUDGE_TASK: [judged(("c1", 0), ("c2", 0))]})
        grades, _ = await labelled(api.deps, cache, again, "white lamp")
    assert grades == {PRODUCT_A: 0, PRODUCT_B: 0}
    assert len(again.requests) == 1


def test_relevant_set_is_kept_while_the_text_is_unchanged() -> None:
    sha = text_sha("black lamp")
    fresh = query_row("q1", relevant={PRODUCT_A: 2})
    judged_row = query_row("q2", relevant={PRODUCT_A: 1}, judged_text_sha=sha)
    assert base_relevant(fresh, sha) == {PRODUCT_A: 2}
    assert base_relevant(judged_row, sha) == {PRODUCT_A: 1}


def test_relevant_set_is_rebuilt_when_the_text_changed() -> None:
    old = query_row("q1", relevant={PRODUCT_A: 1}, judged_text_sha=text_sha("black lamp"))
    assert base_relevant(old, text_sha("white lamp")) == {}


def test_kept_grades_are_never_overwritten_only_absent_ids_are_filled() -> None:
    merged = merge_relevant(
        [PRODUCT_A, PRODUCT_B],
        {PRODUCT_A: 2, PRODUCT_B: 1},
        {PRODUCT_A: 0},
        keep_existing=True,
    )
    assert merged == {PRODUCT_A: 0, PRODUCT_B: 1}
