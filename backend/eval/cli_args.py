import argparse
from collections.abc import Sequence
from pathlib import Path
from typing import get_args

from app.core.config import Settings
from app.search.schemas import SearchConfig
from eval.cli import QUERIES_PATH, RESULTS_PATH
from eval.queries_io import load_queries
from eval.replay import replay_sample
from eval.schemas import EVAL_SEED, SLICES, QueryRow, QuerySlice, QuerySplit
from eval.split import rows_in_split

CONFIGS = get_args(SearchConfig)
SPLITS = get_args(QuerySplit)
PARSER_LUNA = "luna"
PARSER_TERRA = "terra"
PARSER_MODELS = (PARSER_LUNA, PARSER_TERRA)
REASONING_LEVELS = ("none", "low", "medium")
CACHE_MODES = ("on", "off")
CACHE_ON = "on"


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="run_eval")
    parser.add_argument("--config", choices=CONFIGS, required=True)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--parser-model", choices=PARSER_MODELS, default=PARSER_LUNA)
    parser.add_argument("--parser-reasoning", choices=REASONING_LEVELS)
    parser.add_argument("--cache", choices=CACHE_MODES, default="off")
    parser.add_argument("--replay", type=int)
    parser.add_argument("--slice", choices=SLICES, nargs="+", dest="slices")
    parser.add_argument("--queries", type=Path, default=QUERIES_PATH)
    parser.add_argument("--results", type=Path, default=RESULTS_PATH)
    return parser.parse_args(argv)


def tuned_settings(settings: Settings, parser_model: str, reasoning: str | None) -> Settings:
    changes: dict[str, str] = {}
    if parser_model == PARSER_TERRA:
        changes["live_model"] = settings.judge_model
    if reasoning is not None:
        changes["parser_reasoning"] = reasoning
    return settings.model_copy(update=changes)


def only_slices(rows: list[QueryRow], slices: list[QuerySlice] | None) -> list[QueryRow]:
    if slices is None:
        return rows
    chosen: list[QueryRow] = []
    for row in rows:
        if row.slice in slices:
            chosen.append(row)
    return chosen


def choose_rows(
    path: Path, split: QuerySplit, replay: int | None, slices: list[QuerySlice] | None = None
) -> list[QueryRow]:
    rows = only_slices(rows_in_split(load_queries(path), split), slices)
    if replay is None:
        return rows
    return replay_sample(rows, replay, EVAL_SEED)
