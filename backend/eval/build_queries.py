import argparse
import asyncio
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.errors import CerlumeError
from app.core.logging import get_logger
from eval.cli import ABO_CACHE_DIR, QUERIES_PATH, load_local_settings
from eval.paraphrase import paraphrase
from eval.planner import plan_queries
from eval.queries_io import save_queries
from eval.repo import distinct_combos, list_abo_products
from eval.schemas import EVAL_SEED, AboProduct, QueryRow
from eval.split import assign_splits
from eval.tracing import traced
from scripts.abo_alt_images import alt_image_ids
from scripts.abo_deps import open_deps
from scripts.abo_download import HttpDownloader, listings_lines
from scripts.abo_settings import invalid_fields

DEFAULT_TOTAL = 100
BUILD_TRACE = "eval-build"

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


async def with_paraphrases(deps: AppDeps, rows: list[QueryRow]) -> list[QueryRow]:
    rewritten: list[QueryRow] = []
    for row in rows:
        if row.slice != "paraphrase":
            rewritten.append(row)
            continue
        text = await paraphrase(deps.llm, deps.settings, row.query)
        rewritten.append(row.model_copy(update={"query": text}))
    return rewritten


async def build(settings: Settings, total: int, cache_dir: Path, dry_run: bool) -> list[QueryRow]:
    async with open_deps(settings) as deps:
        products = await list_abo_products(deps.pool)
        existing = await distinct_combos(deps.pool)
        with HttpDownloader(cache_dir) as downloader:
            lines = listings_lines(downloader)
            alt = await asyncio.to_thread(alt_image_ids, lines, source_ids(products))
        rows = plan_queries(products, existing, alt, total)
        if dry_run:
            return assign_splits(rows, EVAL_SEED)
        with traced(BUILD_TRACE):
            return assign_splits(await with_paraphrases(deps, rows), EVAL_SEED)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        rows = asyncio.run(build(load_local_settings(), args.n, args.cache_dir, args.dry_run))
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
