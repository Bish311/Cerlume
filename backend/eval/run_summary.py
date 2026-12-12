from dataclasses import dataclass

from app.core.config import Settings
from app.core.llm import EMBED_PROMPT_VERSION
from app.search.prompts import PROMPT_VERSION as PARSE_PROMPT_VERSION
from eval.aggregate import summarize_run, total_degraded
from eval.prompts import JUDGE_PROMPT_VERSION
from eval.schemas import EvalRun, QueryResult

PARSER_CONFIG = "hybrid_parser"
LABELS_UNVERIFIED = "judge-only, unverified"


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


def prompt_versions(config: str) -> dict[str, str]:
    versions = {"embed": EMBED_PROMPT_VERSION, "judge": JUDGE_PROMPT_VERSION}
    if config == PARSER_CONFIG:
        versions["parse"] = PARSE_PROMPT_VERSION
    return versions


def build_eval_run(info: RunInfo, settings: Settings, results: list[QueryResult]) -> EvalRun:
    overall, parts = summarize_run(results)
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
        providers=settings.provider_order,
        prompt_versions=prompt_versions(info.config),
        labels=info.labels,
        degraded_calls=total_degraded(results),
        overall=overall,
        slices=parts,
    )
