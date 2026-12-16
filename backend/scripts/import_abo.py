import argparse
import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from app.core.errors import CerlumeError, NotFound
from app.core.logging import get_logger
from scripts.abo_batch import BATCHES, Batch, select_batch
from scripts.abo_deps import open_deps
from scripts.abo_download import HttpDownloader, listings_lines
from scripts.abo_importer import import_items
from scripts.abo_listings import AboItem
from scripts.abo_report import ImportReport
from scripts.abo_settings import invalid_fields, load_settings

Target = Literal["local", "cloud"]
TARGETS: tuple[Target, ...] = ("local", "cloud")
LIMIT_WITH_WIDER_MESSAGE = "--limit applies to the furniture batch only"
BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_ROOT = BACKEND_DIR / "env"
DEFAULT_CACHE_DIR = BACKEND_DIR.parents[1] / "cerlume-data" / "abo"
ENV_FILE_NAME = ".env"

logger = get_logger(__name__)


def env_file_for(target: Target, root: Path) -> Path:
    path = root / target / ENV_FILE_NAME
    if not path.is_file():
        raise NotFound(f"{target} import needs {path}, which does not exist")
    return path


def count_by_type(items: list[AboItem]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        counts[item.product_type] = counts.get(item.product_type, 0) + 1
    return counts


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="import_abo")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--batch", choices=BATCHES, default="furniture")
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    args = parser.parse_args(argv)
    if args.batch == "wider" and args.limit is not None:
        parser.error(LIMIT_WITH_WIDER_MESSAGE)
    return args


async def run(
    target: Target, limit: int | None, dry_run: bool, cache_dir: Path, batch: Batch = "furniture"
) -> ImportReport:
    env_file = None if dry_run and target == "local" else env_file_for(target, ENV_ROOT)
    settings = None if dry_run or env_file is None else load_settings(env_file)
    with HttpDownloader(cache_dir) as downloader:
        items = await asyncio.to_thread(select_batch, listings_lines(downloader), batch, limit)
        logger.info("selected %d items: %s", len(items), count_by_type(items))
        if settings is None:
            return ImportReport()
        async with open_deps(settings) as deps:
            return await import_items(deps, items, downloader)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        report = asyncio.run(run(args.target, args.limit, args.dry_run, args.cache_dir, args.batch))
    except CerlumeError as error:
        logger.error("import aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    logger.info(
        "imported %d, skipped %d, rejected %d, failed %s, not attempted %d",
        report.imported,
        report.skipped,
        len(report.rejected),
        report.failed,
        len(report.not_attempted),
    )
    return 1 if report.failed or report.not_attempted else 0


if __name__ == "__main__":
    raise SystemExit(main())
