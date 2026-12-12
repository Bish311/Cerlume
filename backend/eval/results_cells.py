from eval.schemas import EvalRun, MetricCi, SliceResult

MICRO_PER_USD = 1_000_000
RANKING_COLUMNS = 4
NO_PROVIDERS = "-"
NOT_AVAILABLE = "n/a"


def interval(metric: MetricCi) -> str:
    return f"{metric.mean:.3f} [{metric.low:.3f}, {metric.high:.3f}]"


def dollars(micro: int) -> str:
    whole, rest = divmod(micro, MICRO_PER_USD)
    return f"${whole}.{rest:06d}"


def cache_cell(run: EvalRun) -> str:
    if run.replay is None:
        return run.cache
    return f"{run.cache} replay={run.replay}"


def degraded_cell(run: EvalRun) -> str:
    flag = f"{run.degraded_calls} DEGRADED" if run.degraded_calls else "0"
    parse = f"parse fail {run.parse_rate.failed}/{run.parse_rate.total}"
    embed = f"embed fail {run.embed_rate.failed}/{run.embed_rate.total}"
    return f"{flag} ({parse}, {embed})"


def models_cell(run: EvalRun) -> str:
    providers = ",".join(run.providers) if run.providers else NO_PROVIDERS
    return (
        f"live={run.live_model} reasoning={run.parser_reasoning} embed={run.embed_model} "
        f"judge={run.judge_model} judge_reasoning={run.judge_reasoning} providers={providers} "
        f"rrf_k={run.rrf_k} floor={run.floor:.2f} paraphrase={run.paraphrase_version}"
    )


def prompts_cell(run: EvalRun) -> str:
    parts: list[str] = []
    for name, version in run.prompt_versions.items():
        parts.append(f"{name}={version}")
    return " ".join(parts)


def ranking_cells(result: SliceResult) -> list[str]:
    if result.scored == 0:
        return [NOT_AVAILABLE] * RANKING_COLUMNS
    return [
        interval(result.recall),
        interval(result.ndcg),
        interval(result.mrr),
        f"{result.judged:.3f}",
    ]
