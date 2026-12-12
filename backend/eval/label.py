import argparse
import asyncio
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from app.catalog.repo_read import get_products_by_ids
from app.core.deps import AppDeps
from app.core.errors import CerlumeError
from app.core.logging import get_logger
from eval.cli import ABO_CACHE_DIR, GRADES_PATH, QUERIES_PATH, load_local_settings
from eval.cli_args import CONFIGS
from eval.grade_cache import GradeCache
from eval.images import ImageSource, open_image_source
from eval.judge import PROMPT_VERSION
from eval.labeler import judge_text, label_pool, merge_relevant, to_uuids
from eval.pooling import pool_candidates
from eval.queries_io import load_queries, save_queries
from eval.runner import RunContext, run_search
from eval.schemas import QueryRow
from eval.session import RUN_ID_CHARS, image_for
from scripts.abo_deps import open_deps
from scripts.abo_download import HttpDownloader
from scripts.abo_settings import invalid_fields

SKIPPED_SLICE = "no_answer"

logger = get_logger(__name__)


async def pooled_ids(deps: AppDeps, row: QueryRow, run_id: str, source: ImageSource) -> list[str]:
    image = await image_for(row, source)
    rankings: dict[str, list[str]] = {}
    for number, config in enumerate(CONFIGS, start=1):
        context = RunContext(deps, config, False, run_id)
        found = await run_search(context, row, number, image)
        rankings[config] = found.ranked
    return pool_candidates(rankings, list(row.relevant))


async def label_row(
    deps: AppDeps, cache: GradeCache, row: QueryRow, run_id: str, source: ImageSource
) -> QueryRow:
    pooled = await pooled_ids(deps, row, run_id, source)
    products = await get_products_by_ids(deps.pool, to_uuids(pooled))
    described = None
    if row.image_product_id is not None:
        described = (await get_products_by_ids(deps.pool, to_uuids([row.image_product_id])))[0]
    result = await label_pool(deps, cache, row, judge_text(row, described), products)
    if result.missing:
        logger.warning("query %s left %d candidates ungraded", row.id, len(result.missing))
    merged = merge_relevant(pooled, result.grades, row.relevant)
    return row.model_copy(update={"relevant": merged})


async def label_all(path: Path) -> int:
    rows = load_queries(path)
    settings = load_local_settings()
    run_id = f"label-{uuid4().hex[:RUN_ID_CHARS]}"
    async with open_deps(settings) as deps:
        cache = GradeCache(GRADES_PATH, PROMPT_VERSION, settings.judge_model)
        with HttpDownloader(ABO_CACHE_DIR) as downloader:
            source = await open_image_source(downloader)
            for index, row in enumerate(rows):
                if row.slice != SKIPPED_SLICE:
                    rows[index] = await label_row(deps, cache, row, f"{run_id}-{index}", source)
                    save_queries(path, rows)
                    logger.info("labelled %s (%d/%d)", row.id, index + 1, len(rows))
    return len(rows)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="label")
    parser.add_argument("--queries", type=Path, default=QUERIES_PATH)
    args = parser.parse_args(argv)
    try:
        asyncio.run(label_all(args.queries))
    except CerlumeError as error:
        logger.error("labelling aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
