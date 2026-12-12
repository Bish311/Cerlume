from pathlib import Path

from eval.schemas import EvalRun, MetricCi, SliceResult

TEXT_ENCODING = "utf-8"
MICRO_PER_USD = 1_000_000
NO_PROVIDERS = "-"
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


def interval(metric: MetricCi) -> str:
    return f"{metric.mean:.3f} [{metric.low:.3f}, {metric.high:.3f}]"


def dollars(micro: int) -> str:
    whole, rest = divmod(micro, MICRO_PER_USD)
    return f"${whole}.{rest:06d}"


def cache_cell(run: EvalRun) -> str:
    if run.replay is None:
        return run.cache
    return f"{run.cache} replay={run.replay}"


def degraded_cell(count: int) -> str:
    return f"{count} DEGRADED" if count else "0"


def models_cell(run: EvalRun) -> str:
    providers = ",".join(run.providers) if run.providers else NO_PROVIDERS
    return (
        f"live={run.live_model} reasoning={run.parser_reasoning} embed={run.embed_model} "
        f"judge={run.judge_model} providers={providers}"
    )


def prompts_cell(run: EvalRun) -> str:
    parts: list[str] = []
    for name, version in run.prompt_versions.items():
        parts.append(f"{name}={version}")
    return " ".join(parts)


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
        interval(result.recall),
        interval(result.ndcg),
        interval(result.mrr),
        f"{result.abstain_rate:.3f}",
        f"{result.p50_ms:.1f}",
        f"{result.p95_ms:.1f}",
        dollars(result.cost_per_1k_microusd),
        degraded_cell(run.degraded_calls),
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
