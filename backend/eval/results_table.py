from pathlib import Path

from eval.results_cells import (
    cache_cell,
    degraded_cell,
    dollars,
    models_cell,
    prompts_cell,
    ranking_cells,
)
from eval.schemas import EvalRun, SliceResult

TEXT_ENCODING = "utf-8"
COLUMNS = (
    "date",
    "commit",
    "config",
    "split",
    "cache",
    "slice",
    "queries",
    "scored",
    "recall@10",
    "nDCG@10",
    "MRR",
    "judged@10",
    "abstain",
    "p50 ms",
    "p95 ms",
    "cost per 1k",
    "degraded",
    "models",
    "prompts",
    "labels",
)
RESULTS_HEADER = (
    "# Search eval results\n\n"
    "Labels are judge-only and unverified until the 20-row hand check is done. "
    "A row flagged DEGRADED had failed model calls and fell back silently, so its numbers "
    "are not comparable.\n\n"
    "| " + " | ".join(COLUMNS) + " |\n"
    "| " + " | ".join(["---"] * len(COLUMNS)) + " |\n"
)


def format_row(run: EvalRun, result: SliceResult) -> str:
    cells = [
        run.date,
        run.commit,
        run.config,
        run.split,
        cache_cell(run),
        result.slice,
        str(result.queries),
        str(result.scored),
        *ranking_cells(result),
        f"{result.abstain_rate:.3f}",
        f"{result.p50_ms:.1f}",
        f"{result.p95_ms:.1f}",
        dollars(result.cost_per_1k_microusd),
        degraded_cell(run),
        models_cell(run),
        prompts_cell(run),
        run.labels,
    ]
    return "| " + " | ".join(cells) + " |"


def format_results_rows(run: EvalRun) -> str:
    rows = [format_row(run, run.overall)]
    for result in run.slices:
        rows.append(format_row(run, result))
    return "\n".join(rows)


def append_rows(path: Path, rows: str) -> None:
    if not path.is_file():
        path.write_text(RESULTS_HEADER, encoding=TEXT_ENCODING, newline="")
    with path.open("a", encoding=TEXT_ENCODING, newline="") as handle:
        handle.write(rows + "\n")
