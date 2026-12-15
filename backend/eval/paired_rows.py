from pathlib import Path

from eval.results_table import TEXT_ENCODING, append_rows
from eval.schemas import EvalRun

PAIRED_TITLE = "## Paired bootstrap on nDCG@10"
PAIRED_COLUMNS = (
    "date",
    "base",
    "candidate",
    "split",
    "slice",
    "shared queries",
    "mean diff [low, high]",
    "iters",
    "seed",
    "labels",
)
PAIRED_HEADER = (
    f"\n{PAIRED_TITLE}\n\n"
    "Diff is candidate minus base on per-query nDCG@10, paired by query id. "
    "The interval is the 2.5th to 97.5th percentile of resampled mean diffs.\n\n"
    "| " + " | ".join(PAIRED_COLUMNS) + " |\n"
    "| " + " | ".join(["---"] * len(PAIRED_COLUMNS)) + " |"
)


def run_cell(run: EvalRun) -> str:
    return f"{run.config} ({run.run_id}, {run.commit}, reasoning={run.parser_reasoning})"


def paired_row(base: EvalRun, cand: EvalRun, slice_name: str, cells: list[str]) -> str:
    start = [cand.date, run_cell(base), run_cell(cand), cand.split, slice_name]
    return "| " + " | ".join(start + cells + [cand.labels]) + " |"


def append_paired(path: Path, row: str) -> None:
    has_header = path.is_file() and PAIRED_TITLE in path.read_text(encoding=TEXT_ENCODING)
    if not has_header:
        append_rows(path, PAIRED_HEADER)
    append_rows(path, row)
