import argparse
import asyncio
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from app.core.errors import CerlumeError
from app.core.logging import get_logger
from eval.cli import ABO_CACHE_DIR, GRADES_PATH, QUERIES_PATH, RUNS_DIR, load_local_settings
from eval.grade_cache import GradeCache
from eval.guards import ensure_budget_available
from eval.images import open_image_source
from eval.judge import PROMPT_VERSION
from eval.label_row import LabelContext, label_row
from eval.queries_io import load_queries, save_queries
from eval.run_files import load_saved_rankings, run_path
from eval.schemas import SLICE_NO_ANSWER
from eval.session import RUN_ID_CHARS
from scripts.abo_deps import open_deps
from scripts.abo_download import HttpDownloader
from scripts.abo_settings import invalid_fields

logger = get_logger(__name__)


def rankings_paths(names: list[str]) -> list[Path]:
    paths: list[Path] = []
    for name in names:
        paths.append(Path(name) if Path(name).is_file() else run_path(RUNS_DIR, name))
    return paths


async def label_all(path: Path, rankings: list[str]) -> int:
    rows = load_queries(path)
    saved = load_saved_rankings(rankings_paths(rankings)) if rankings else None
    settings = load_local_settings()
    run_id = f"label-{uuid4().hex[:RUN_ID_CHARS]}"
    labelled = 0
    async with open_deps(settings) as deps:
        await ensure_budget_available(deps.pool, settings)
        cache = GradeCache(GRADES_PATH, PROMPT_VERSION, settings.judge_model)
        with HttpDownloader(ABO_CACHE_DIR) as downloader:
            context = LabelContext(deps, cache, run_id, await open_image_source(downloader))
            for index, row in enumerate(rows):
                if row.slice == SLICE_NO_ANSWER or (saved is not None and row.id not in saved):
                    continue
                found = None if saved is None else saved[row.id]
                rows[index] = await label_row(context, row, found)
                save_queries(path, rows)
                labelled += 1
                logger.info("labelled %s (%d/%d)", row.id, index + 1, len(rows))
    return labelled


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="label")
    parser.add_argument("--queries", type=Path, default=QUERIES_PATH)
    parser.add_argument("--rankings", nargs="+", default=[])
    args = parser.parse_args(argv)
    try:
        asyncio.run(label_all(args.queries, args.rankings))
    except CerlumeError as error:
        logger.error("labelling aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
