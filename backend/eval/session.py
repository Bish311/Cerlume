import argparse
from typing import cast
from uuid import uuid4

from app.core.cache import create_flush_client, flush_query_cache
from app.core.clock import utc_today
from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.errors import EvalFailure
from app.core.logging import get_logger
from app.search.schemas import SearchConfig
from eval.aggregate import apply_costs
from eval.cli import ABO_CACHE_DIR, commit_hash, load_local_settings
from eval.cli_args import CACHE_ON, choose_rows, tuned_settings
from eval.images import ImageSource, open_image_source
from eval.repo import trace_costs
from eval.results_table import append_rows, format_results_rows
from eval.run_summary import RunInfo, build_eval_run
from eval.runner import RunContext, needs_image, run_search
from eval.schemas import QueryResult, QueryRow
from scripts.abo_deps import open_deps
from scripts.abo_download import HttpDownloader

RUN_ID_CHARS = 8

logger = get_logger(__name__)


async def flush_cache(settings: Settings) -> None:
    if not settings.redis_url:
        raise EvalFailure("--cache on needs REDIS_URL in the env file")
    client = create_flush_client(settings.redis_url)
    try:
        logger.info("flushed %d cached queries", await flush_query_cache(client))
    finally:
        await client.aclose()


async def image_for(row: QueryRow, source: ImageSource) -> bytes | None:
    if not needs_image(row):
        return None
    if row.image_id is None:
        raise EvalFailure(f"query {row.id} needs an image but has no image_id")
    return await source.load(row.image_id)


async def execute(
    deps: AppDeps, rows: list[QueryRow], args: argparse.Namespace, run_id: str, source: ImageSource
) -> list[QueryResult]:
    context = RunContext(deps, cast(SearchConfig, args.config), args.cache == CACHE_ON, run_id)
    results: list[QueryResult] = []
    for number, row in enumerate(rows, start=1):
        image = await image_for(row, source)
        results.append(await run_search(context, row, number, image))
    return results


async def run(args: argparse.Namespace) -> str:
    settings = tuned_settings(load_local_settings(), args.parser_model, args.parser_reasoning)
    rows = choose_rows(args.queries, args.split, args.replay, args.slices)
    run_id = uuid4().hex[:RUN_ID_CHARS]
    if args.cache == CACHE_ON:
        await flush_cache(settings)
    async with open_deps(settings) as deps:
        with HttpDownloader(ABO_CACHE_DIR) as downloader:
            source = await open_image_source(downloader)
            results = await execute(deps, rows, args, run_id, source)
        trace_ids: list[str] = []
        for result in results:
            trace_ids.append(result.trace_id)
        costed = apply_costs(results, await trace_costs(deps.pool, trace_ids))
    info = RunInfo(
        run_id,
        utc_today().isoformat(),
        commit_hash(),
        args.config,
        args.split,
        args.cache,
        args.replay,
    )
    append_rows(args.results, format_results_rows(build_eval_run(info, settings, costed)))
    return run_id
