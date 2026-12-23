from pathlib import Path

import asyncpg
import pytest

from app.core.config import Settings
from app.core.errors import EvalFailure, NotFound
from app.core.llm import EMBED_PROMPT_VERSION
from app.search import hybrid
from eval.build_queries import DEFAULT_TOTAL
from eval.build_queries import parse_args as parse_build_args
from eval.cli_args import choose_rows, parse_args, tuned_settings
from eval.images import open_image_source
from eval.paraphrase import PARAPHRASE_TASK, build_request, paraphrase
from eval.paraphrase_rows import with_paraphrases
from eval.queries_io import load_queries, save_queries
from eval.query_output import check_target, publish_queries
from eval.run_summary import LABELS_UNVERIFIED, RunInfo, build_eval_run
from eval.schemas import EVAL_SEED, ParaphraseOutput
from tests.api_support import api_client
from tests.eval_support import PRODUCT_A, RATES, query_result, query_row
from tests.fakes import FakeLlm
from tests.import_support import FakeDownloader, abo_item

REPLAY_SIZE = 12
FAILED = 2
RRF_OVERRIDE = 40
FLOOR_OVERRIDE = 0.25
SLICE_PAIR = 2
INFO = RunInfo("run1", "2026-12-12", "7ae6910", "hybrid_parser", "dev", "off", None)


def scripted(*texts: str) -> FakeLlm:
    outputs: list[ParaphraseOutput] = []
    for text in texts:
        outputs.append(ParaphraseOutput(text=text))
    return FakeLlm(json_responses={PARAPHRASE_TASK: list(outputs)})


def test_run_arguments_parse_choices_and_defaults() -> None:
    args = parse_args(["--config", "hybrid", "--split", "test"])
    assert args.cache == "off"
    assert args.parser_model == "luna"
    assert args.replay is None
    with pytest.raises(SystemExit):
        parse_args(["--config", "rerank", "--split", "test"])


def test_parser_reasoning_can_be_switched_off() -> None:
    argv = ["--config", "hybrid_parser", "--split", "test", "--parser-reasoning", "none"]
    assert parse_args(argv).parser_reasoning == "none"


def test_terra_parser_baseline_swaps_the_live_model(settings: Settings) -> None:
    tuned = tuned_settings(settings, "terra", "medium")
    assert tuned.live_model == settings.judge_model
    assert tuned.parser_reasoning == "medium"
    assert tuned_settings(settings, "luna", None) == settings


def test_choose_rows_filters_the_split_and_replays_with_repeats(tmp_path: Path) -> None:
    path = tmp_path / "queries.jsonl"
    rows = [query_row("q1"), query_row("q2", split="test"), query_row("q3")]
    save_queries(path, rows)
    assert choose_rows(path, "dev", None) == [rows[0], rows[2]]
    replayed = choose_rows(path, "dev", REPLAY_SIZE)
    assert replayed == choose_rows(path, "dev", REPLAY_SIZE)
    assert len(replayed) == REPLAY_SIZE
    assert EVAL_SEED


def test_choose_rows_can_be_limited_to_slices(tmp_path: Path) -> None:
    path = tmp_path / "queries.jsonl"
    save_queries(path, [query_row("q1"), query_row("q2", "image"), query_row("q3", "no_answer")])
    chosen = choose_rows(path, "dev", None, ["image", "no_answer"])
    assert len(chosen) == SLICE_PAIR
    assert chosen[0].slice == "image"
    assert parse_args(["--config", "hybrid", "--split", "dev", "--slice", "image"]).slices == [
        "image"
    ]


def test_eval_run_carries_models_prompts_and_degraded_total(settings: Settings) -> None:
    results = [
        query_result("q1", [PRODUCT_A], {PRODUCT_A: 1}).model_copy(update={"degraded_calls": 1}),
        query_result("q2", [PRODUCT_A], {PRODUCT_A: 1}).model_copy(update={"degraded_calls": 1}),
    ]
    run = build_eval_run(INFO, settings, results, RATES)
    assert run.degraded_calls == FAILED
    assert run.labels == LABELS_UNVERIFIED
    assert run.live_model == settings.live_model
    assert run.judge_model == settings.judge_model
    assert run.prompt_versions == {
        "embed": EMBED_PROMPT_VERSION,
        "judge": "judge-v1",
        "parse": "parse-v2",
    }
    assert run.overall.slice == "all"
    assert run.slices[0].slice == "attribute"


def test_eval_run_records_tuning_constants_and_call_rates(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hybrid, "RRF_K", 40)
    monkeypatch.setattr(hybrid, "IMAGE_ONLY_MIN_SIMILARITY", 0.25)
    run = build_eval_run(INFO, settings, [query_result("q1", [PRODUCT_A], {PRODUCT_A: 1})], RATES)
    assert run.rrf_k == RRF_OVERRIDE
    assert run.floor == FLOOR_OVERRIDE
    assert run.judge_reasoning == settings.judge_reasoning
    assert run.paraphrase_version == "paraphrase-v1"
    assert run.parse_rate == RATES.parse
    assert run.embed_rate == RATES.embed


def test_slice_filtered_run_names_its_slices_instead_of_all(settings: Settings) -> None:
    info = RunInfo(
        "run1", "2026-12-12", "7ae6910", "hybrid", "dev", "off", None, slices=["image", "no_answer"]
    )
    results = [query_result("q1", [PRODUCT_A], {PRODUCT_A: 1}, "image")]
    assert build_eval_run(info, settings, results, RATES).overall.slice == "image+no_answer"


def test_parser_prompt_is_listed_only_for_the_parser_config(settings: Settings) -> None:
    info = RunInfo("run1", "2026-12-12", "7ae6910", "hybrid", "dev", "off", None)
    run = build_eval_run(info, settings, [query_result("q1", [PRODUCT_A], {PRODUCT_A: 1})], RATES)
    assert "parse" not in run.prompt_versions


def test_paraphrase_request_uses_luna_low_with_the_strict_schema(settings: Settings) -> None:
    request = build_request(settings, "black metal lamp")
    assert request.task == PARAPHRASE_TASK == "eval_paraphrase"
    assert request.model == settings.live_model
    assert request.reasoning == "low"
    assert request.json_schema is not None


async def test_paraphrase_returns_clean_text_and_rejects_copies(settings: Settings) -> None:
    llm = scripted("  dark metallic table light ", "Black Metal Lamp", "   ")
    assert await paraphrase(llm, settings, "black metal lamp") == "dark metallic table light"
    with pytest.raises(EvalFailure):
        await paraphrase(llm, settings, "black metal lamp")
    with pytest.raises(EvalFailure):
        await paraphrase(llm, settings, "black metal lamp")


async def test_only_paraphrase_rows_are_rewritten(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    rows = [query_row("a1"), query_row("p1", "paraphrase", query="black metal lamp")]
    async with api_client(settings, pool, scripted("dark metallic lamp")) as api:
        rewritten = await with_paraphrases(api.deps, rows, tmp_path / "queries.jsonl")
    assert rewritten[0] == rows[0]
    assert rewritten[1].query == "dark metallic lamp"
    assert rewritten[1].id == "p1"


def test_build_arguments_default_to_a_hundred_queries() -> None:
    assert parse_build_args([]).n == DEFAULT_TOTAL


async def test_image_source_downloads_once_and_rejects_unknown_ids() -> None:
    downloader = FakeDownloader([abo_item(1)])
    source = await open_image_source(downloader)
    first = await source.load("img1")
    assert await source.load("img1") == first
    assert len(downloader.requested) == len(set(downloader.requested))
    with pytest.raises(NotFound):
        await source.load("missing")


async def test_a_repeated_paraphrase_is_retried_once(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    rows = [query_row("p1", "paraphrase", query="black metal lamp")]
    llm = scripted("Black metal lamp", "dark metallic lamp")
    async with api_client(settings, pool, llm) as api:
        rewritten = await with_paraphrases(api.deps, rows, tmp_path / "queries.jsonl")
    assert rewritten[0].query == "dark metallic lamp"
    assert llm.calls == [PARAPHRASE_TASK, PARAPHRASE_TASK]


async def test_a_row_that_keeps_repeating_is_skipped_not_fatal(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    rows = [
        query_row("p1", "paraphrase", query="black metal lamp"),
        query_row("a1"),
        query_row("p2", "paraphrase", query="white wood bed"),
    ]
    llm = scripted("black metal lamp", "BLACK METAL LAMP", "pale timber bed")
    async with api_client(settings, pool, llm) as api:
        rewritten = await with_paraphrases(api.deps, rows, tmp_path / "queries.jsonl")
    assert rewritten[0].id == "a1"
    assert rewritten[1].query == "pale timber bed"
    assert len(rewritten) == SLICE_PAIR


async def test_paraphrase_progress_is_written_after_every_row(
    settings: Settings, pool: asyncpg.Pool, tmp_path: Path
) -> None:
    path = tmp_path / "queries.jsonl"
    rows = [query_row("p1", "paraphrase", query="black metal lamp")]
    async with api_client(settings, pool, scripted("dark metallic lamp")) as api:
        await with_paraphrases(api.deps, rows, path)
    assert load_queries(path)[0].query == "dark metallic lamp"


def test_an_existing_output_file_is_not_overwritten_without_force(tmp_path: Path) -> None:
    target = tmp_path / "queries.jsonl"
    check_target(target, False)
    target.write_text("{}\n", encoding="utf-8")
    with pytest.raises(EvalFailure):
        check_target(target, False)
    check_target(target, True)
    assert parse_build_args(["--force"]).force
    assert not parse_build_args([]).force


def test_publishing_replaces_the_target_and_removes_the_partial_file(tmp_path: Path) -> None:
    target = tmp_path / "queries.jsonl"
    partial = tmp_path / "queries.jsonl.part"
    save_queries(partial, [query_row("q1")])
    publish_queries(target, partial, [query_row("q1"), query_row("q2", split="test")])
    assert len(load_queries(target)) == SLICE_PAIR
    assert not partial.exists()
