from dataclasses import dataclass

from app.catalog.repo_read import get_products_by_ids
from app.catalog.schemas import Product
from app.core.deps import AppDeps
from app.core.errors import EvalFailure
from app.core.logging import get_logger
from eval.cli_args import CONFIGS
from eval.grade_cache import GradeCache
from eval.images import ImageSource
from eval.judge import JudgeResult
from eval.labeler import (
    base_relevant,
    judge_text,
    label_pool,
    merge_relevant,
    text_sha,
    to_uuids,
)
from eval.pooling import pool_candidates
from eval.runner import RunContext, run_search
from eval.schemas import QueryRow
from eval.session import image_for
from eval.tracing import traced

JUDGE_TRACE_PREFIX = "eval-judge-"

logger = get_logger(__name__)


@dataclass(frozen=True)
class LabelContext:
    deps: AppDeps
    cache: GradeCache
    run_id: str
    source: ImageSource | None


async def source_product(deps: AppDeps, row: QueryRow) -> Product | None:
    if row.image_product_id is None:
        return None
    found = await get_products_by_ids(deps.pool, to_uuids([row.image_product_id]))
    if not found:
        raise EvalFailure(f"query {row.id} points at a product that is not in the catalogue")
    return found[0]


async def live_rankings(context: LabelContext, row: QueryRow) -> dict[str, list[str]]:
    if context.source is None:
        raise EvalFailure("live pooling needs an image source")
    image = await image_for(row, context.source)
    rankings: dict[str, list[str]] = {}
    for number, config in enumerate(CONFIGS, start=1):
        run = RunContext(context.deps, config, False, f"{context.run_id}-{row.id}")
        rankings[config] = (await run_search(run, row, number, image)).ranked
    return rankings


def unjudged(pooled: list[str], base: dict[str, int], keep_existing: bool) -> list[str]:
    if not keep_existing:
        return pooled
    left: list[str] = []
    for product_id in pooled:
        if product_id not in base:
            left.append(product_id)
    return left


async def label_row(
    context: LabelContext, row: QueryRow, saved: dict[str, list[str]] | None
) -> QueryRow:
    described = await source_product(context.deps, row)
    text = judge_text(row, described)
    sha = text_sha(text)
    base = base_relevant(row, sha)
    keep_existing = row.judged_text_sha == sha
    seeds = list(base)
    if row.image_product_id is not None and row.image_product_id not in seeds:
        seeds.append(row.image_product_id)
    rankings = saved if saved is not None else await live_rankings(context, row)
    pooled = pool_candidates(rankings, seeds)
    products = await get_products_by_ids(
        context.deps.pool, to_uuids(unjudged(pooled, base, keep_existing))
    )
    result = JudgeResult({}, [])
    if products:
        with traced(JUDGE_TRACE_PREFIX + context.run_id):
            result = await label_pool(context.deps, context.cache, text, products)
    if result.missing:
        logger.warning("query %s left %d candidates ungraded", row.id, len(result.missing))
    merged = merge_relevant(pooled, result.grades, base, keep_existing)
    done = keep_existing or not result.missing
    return row.model_copy(update={"relevant": merged, "judged_text_sha": sha if done else None})
