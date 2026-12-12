from pathlib import Path

import asyncpg
import pytest

from app.core.config import Settings
from app.core.errors import EvalFailure
from eval.grade_cache import GradeCache
from eval.judge import JUDGE_TASK, PROMPT_VERSION
from eval.label_row import LabelContext, label_row, source_product
from eval.labeler import text_sha
from eval.run_files import load_saved_rankings, run_path, save_run
from tests.api_support import api_client
from tests.eval_support import eval_run, judged, lamp_ids, query_result, query_row
from tests.search_support import TraceLlm

RUN_ID = "label-abc12345-0"
MISSING_PRODUCT = "99999999-9999-4999-8999-999999999999"
TOP = 2


async def test_missing_source_product_raises_a_core_error(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    row = query_row("q1", "image", image_product_id=MISSING_PRODUCT, image_id="alt1")
    async with api_client(settings, pool, TraceLlm({})) as api:
        with pytest.raises(EvalFailure):
            await source_product(api.deps, row)


async def test_labelling_from_saved_rankings_judges_the_pool_under_a_judge_trace(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    ids = await lamp_ids(pool)
    pooled = sorted(ids[:3])
    row = query_row("q1", query="black lamp", relevant={ids[0]: TOP})
    llm = TraceLlm({JUDGE_TASK: [judged(("c1", 0), ("c2", 1), ("c3", TOP))]})
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    async with api_client(settings, pool, llm) as api:
        context = LabelContext(api.deps, cache, RUN_ID, None)
        labelled = await label_row(context, row, {"hybrid": ids[:3], "vector_only": ids[1:3]})
    assert llm.traces == ["eval-judge-label-abc12345-0"]
    assert labelled.relevant == {pooled[0]: 0, pooled[1]: 1, pooled[2]: TOP}
    assert labelled.judged_text_sha == text_sha("black lamp")


async def test_changed_text_rebuilds_the_relevant_set(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    ids = await lamp_ids(pool)
    stale = query_row(
        "q1",
        query="white lamp",
        relevant={ids[5]: TOP},
        judged_text_sha=text_sha("black lamp"),
    )
    llm = TraceLlm({JUDGE_TASK: [judged(("c1", 1))]})
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    async with api_client(settings, pool, llm) as api:
        labelled = await label_row(
            LabelContext(api.deps, cache, RUN_ID, None), stale, {"h": [ids[0]]}
        )
    assert labelled.relevant == {ids[0]: 1}
    assert labelled.judged_text_sha == text_sha("white lamp")


async def test_unchanged_text_keeps_earlier_grades_and_judges_only_new_pairs(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    ids = await lamp_ids(pool)
    row = query_row(
        "q1", query="black lamp", relevant={ids[5]: 1}, judged_text_sha=text_sha("black lamp")
    )
    llm = TraceLlm({JUDGE_TASK: [judged(("c1", TOP))]})
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    async with api_client(settings, pool, llm) as api:
        labelled = await label_row(
            LabelContext(api.deps, cache, RUN_ID, None), row, {"h": [ids[0]]}
        )
    assert labelled.relevant == {ids[5]: 1, ids[0]: TOP}
    assert len(llm.traces) == 1


def test_saved_rankings_are_grouped_by_query_and_run(tmp_path: Path) -> None:
    first = eval_run().model_copy(update={"run_id": "r1"})
    second = eval_run().model_copy(update={"run_id": "r2"})
    save_run(run_path(tmp_path, "r1"), first, [query_result("q1", ["a", "b"], {})])
    save_run(run_path(tmp_path, "r2"), second, [query_result("q1", ["c"], {})])
    grouped = load_saved_rankings([run_path(tmp_path, "r1"), run_path(tmp_path, "r2")])
    assert grouped == {"q1": {"r1": ["a", "b"], "r2": ["c"]}}


async def test_a_hand_edited_grade_survives_a_relabel(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    ids = await lamp_ids(pool)
    row = query_row(
        "q1", query="black lamp", relevant={ids[0]: 0}, judged_text_sha=text_sha("black lamp")
    )
    llm = TraceLlm({JUDGE_TASK: [judged(("c1", TOP))]})
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    async with api_client(settings, pool, llm) as api:
        context = LabelContext(api.deps, cache, RUN_ID, None)
        labelled = await label_row(context, row, {"h": [ids[0], ids[1]]})
    assert labelled.relevant == {ids[0]: 0, ids[1]: TOP}
    assert len(llm.traces) == 1


async def test_ungraded_pairs_leave_a_first_label_open_for_a_retry(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    ids = await lamp_ids(pool)
    row = query_row("q1", query="black lamp", relevant={ids[0]: TOP})
    llm = TraceLlm({JUDGE_TASK: [judged(), judged()]})
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    async with api_client(settings, pool, llm) as api:
        context = LabelContext(api.deps, cache, RUN_ID, None)
        labelled = await label_row(context, row, {"h": [ids[0], ids[1]]})
    assert labelled.relevant == {ids[0]: TOP}
    assert labelled.judged_text_sha is None


async def test_ungraded_pairs_keep_the_marker_on_an_already_labelled_row(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    ids = await lamp_ids(pool)
    sha = text_sha("black lamp")
    row = query_row("q1", query="black lamp", relevant={ids[0]: 0}, judged_text_sha=sha)
    llm = TraceLlm({JUDGE_TASK: [judged(), judged()]})
    cache = GradeCache(tmp_path / "grades.json", PROMPT_VERSION, settings.judge_model)
    async with api_client(settings, pool, llm) as api:
        context = LabelContext(api.deps, cache, RUN_ID, None)
        labelled = await label_row(context, row, {"h": [ids[0], ids[1]]})
    assert labelled.relevant == {ids[0]: 0}
    assert labelled.judged_text_sha == sha
