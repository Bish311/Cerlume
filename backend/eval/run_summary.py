from dataclasses import dataclass

from app.core.config import Settings
from app.core.llm import EMBED_PROMPT_VERSION
from app.search import hybrid
from app.search.prompts import PROMPT_VERSION as PARSE_PROMPT_VERSION
from eval.aggregate import summarize_run, total_degraded
from eval.prompts import JUDGE_PROMPT_VERSION, PARAPHRASE_PROMPT_VERSION
from eval.schemas import ALL_LABEL, CallRates, EvalRun, QueryResult

PARSER_CONFIG = "hybrid_parser"
LABELS_UNVERIFIED = "judge-only, unverified"
SLICE_JOINER = "+"


@dataclass(frozen=True)
class RunInfo:
    run_id: str
    date: str
    commit: str
    config: str
    split: str
    cache: str
    replay: int | None
    labels: str = LABELS_UNVERIFIED
    slices: list[str] | None = None


def prompt_versions(config: str) -> dict[str, str]:
    versions = {"embed": EMBED_PROMPT_VERSION, "judge": JUDGE_PROMPT_VERSION}
    if config == PARSER_CONFIG:
        versions["parse"] = PARSE_PROMPT_VERSION
    return versions


def overall_label(slices: list[str] | None) -> str:
    return SLICE_JOINER.join(slices) if slices else ALL_LABEL


def build_eval_run(
    info: RunInfo, settings: Settings, results: list[QueryResult], rates: CallRates
) -> EvalRun:
    overall, parts = summarize_run(results, overall_label(info.slices))
    return EvalRun(
        run_id=info.run_id,
        date=info.date,
        commit=info.commit,
        config=info.config,
        split=info.split,
        cache=info.cache,
        replay=info.replay,
        live_model=settings.live_model,
        parser_reasoning=settings.parser_reasoning,
        embed_model=settings.embed_model,
        judge_model=settings.judge_model,
        judge_reasoning=settings.judge_reasoning,
        providers=settings.provider_order,
        rrf_k=hybrid.RRF_K,
        floor=hybrid.IMAGE_ONLY_MIN_SIMILARITY,
        paraphrase_version=PARAPHRASE_PROMPT_VERSION,
        parse_rate=rates.parse,
        embed_rate=rates.embed,
        prompt_versions=prompt_versions(info.config),
        labels=info.labels,
        degraded_calls=total_degraded(results),
        overall=overall,
        slices=parts,
    )
