import argparse
import asyncio
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.errors import CerlumeError, EvalFailure
from app.core.logging import get_logger
from eval.cli import ABO_CACHE_DIR, QUERIES_PATH, load_local_settings
from eval.guards import ensure_budget_available
from eval.paraphrase import paraphrase
from eval.planner import NO_ANSWER_IMAGE_COUNT, Catalog, plan_queries
from eval.queries_io import save_queries
from eval.repo import distinct_combos, list_abo_products
from eval.schemas import EVAL_SEED, SLICE_PARAPHRASE, AboProduct, QueryRow
from eval.split import assign_splits
from eval.tracing import traced
from scripts.abo_alt_images import alt_image_ids, offcatalog_images
from scripts.abo_deps import open_deps
from scripts.abo_download import HttpDownloader, images_index, listings_lines
from scripts.abo_settings import invalid_fields

DEFAULT_TOTAL = 100
BUILD_TRACE = "eval-build"
PARAPHRASE_ATTEMPTS = 2

logger = get_logger(__name__)


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="build_queries")
    parser.add_argument("--n", type=int, default=DEFAULT_TOTAL)
    parser.add_argument("--out", type=Path, default=QUERIES_PATH)
    parser.add_argument("--cache-dir", type=Path, default=ABO_CACHE_DIR)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def source_ids(products: list[AboProduct]) -> set[str]:
    ids: set[str] = set()
    for product in products:
        ids.add(product.source_id)
    return ids


async def paraphrased_row(deps: AppDeps, row: QueryRow) -> QueryRow | None:
    for _ in range(PARAPHRASE_ATTEMPTS):
        try:
            text = await paraphrase(deps.llm, deps.settings, row.query)
        except EvalFailure as error:
            logger.warning("paraphrase of %s rejected: %s", row.id, error)
        else:
            return row.model_copy(update={"query": text})
    logger.warning("skipping %s, no usable paraphrase", row.id)
    return None


async def with_paraphrases(deps: AppDeps, rows: list[QueryRow], path: Path) -> list[QueryRow]:
    done: list[QueryRow] = []
    for row in rows:
        if row.slice != SLICE_PARAPHRASE:
            done.append(row)
            continue
        rewritten = await paraphrased_row(deps, row)
        if rewritten is not None:
            done.append(rewritten)
        save_queries(path, done)
    return done


async def build(
    settings: Settings, total: int, cache_dir: Path, dry_run: bool, path: Path
) -> list[QueryRow]:
    async with open_deps(settings) as deps:
        products = await list_abo_products(deps.pool)
        existing = await distinct_combos(deps.pool)
        with HttpDownloader(cache_dir) as downloader:
            index = await asyncio.to_thread(images_index, downloader)
            alt = await asyncio.to_thread(
                alt_image_ids, listings_lines(downloader), source_ids(products)
            )
            off = await asyncio.to_thread(
                offcatalog_images, listings_lines(downloader), index, NO_ANSWER_IMAGE_COUNT
            )
        rows = plan_queries(Catalog(products, existing, alt, off), total)
        if dry_run:
            return assign_splits(rows, EVAL_SEED)
        await ensure_budget_available(deps.pool, settings)
        with traced(BUILD_TRACE):
            return assign_splits(await with_paraphrases(deps, rows, path), EVAL_SEED)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        rows = asyncio.run(
            build(load_local_settings(), args.n, args.cache_dir, args.dry_run, args.out)
        )
    except CerlumeError as error:
        logger.error("build aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    if args.dry_run:
        logger.info("dry run planned %d queries, nothing written", len(rows))
        return 0
    save_queries(args.out, rows)
    logger.info("wrote %d queries to %s", len(rows), args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
