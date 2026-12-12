from pathlib import Path

from eval.results_table import RESULTS_HEADER, append_rows, format_results_rows
from tests.eval_support import eval_run

RESULTS_PATH = Path(__file__).resolve().parents[1] / "eval" / "results.md"
MODELS = (
    "live=openai/gpt-6-luna reasoning=low embed=google/gemini-embedding-2 "
    "judge=openai/gpt-6.1-terra providers=-"
)
PREFIX = "| 2026-12-12 | 7ae6910 | hybrid_parser | dev | off | "
SUFFIX_CLEAN = f" | 0 | {MODELS} | parse=parse-v1 judge=judge-v1 | judge-only, unverified |"
STATS = "50 | 45 | 0.812 [0.700, 0.900] | 0.700 [0.600, 0.800] | 0.600 [0.500, 0.700] | 0.100 | "
LATENCY = "120.0 | 340.5 | "
ALL_ROW = PREFIX + "all | " + STATS + LATENCY + "$0.800000" + SUFFIX_CLEAN
SLICE_ROW = PREFIX + "attribute | " + STATS + LATENCY + "$0.012345" + SUFFIX_CLEAN
DEGRADED_CELL = " | 3 DEGRADED | "
APPENDED_ROWS = 2


def test_format_results_rows_matches_expected_markdown() -> None:
    assert format_results_rows(eval_run()) == ALL_ROW + "\n" + SLICE_ROW


def test_degraded_run_is_flagged_on_every_row() -> None:
    rows = format_results_rows(eval_run(degraded=3)).split("\n")
    assert len(rows) == APPENDED_ROWS
    for row in rows:
        assert DEGRADED_CELL in row


def test_replay_run_names_the_replay_size_in_the_cache_cell() -> None:
    run = eval_run().model_copy(update={"replay": 300, "cache": "on"})
    assert "| on replay=300 | all |" in format_results_rows(run)


def test_results_file_holds_only_the_header() -> None:
    assert RESULTS_PATH.read_text(encoding="utf-8") == RESULTS_HEADER


def test_append_rows_writes_header_once_then_rows(tmp_path: Path) -> None:
    target = tmp_path / "results.md"
    append_rows(target, format_results_rows(eval_run()))
    append_rows(target, format_results_rows(eval_run()))
    text = target.read_text(encoding="utf-8")
    assert text.startswith(RESULTS_HEADER)
    assert text.count(ALL_ROW) == APPENDED_ROWS
    assert text.endswith("\n")
