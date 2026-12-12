import argparse
from typing import cast
from uuid import uuid4

from app.core.cache import create_flush_client, flush_query_cache
from app.core.clock import utc_today
from app.core.config import Settings
from app.core.errors import EvalFailure
from app.core.logging import get_logger
from app.search.schemas import SearchConfig
from eval.aggregate import apply_costs
from eval.cli import ABO_CACHE_DIR, RUNS_DIR, commit_hash, load_local_settings
from eval.cli_args import CACHE_ON, choose_rows, tuned_settings
from eval.guards import ensure_budget_available, ensure_no_budget_stops
from eval.images import ImageSource, open_image_source
from eval.repo import call_rates, trace_costs
from eval.results_table import append_rows, format_results_rows
from eval.run_files import run_path, save_run
from eval.run_summary import RunInfo, build_eval_run
from eval.runner import RunContext, needs_image, run_search, warm_up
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
    context: RunContext, rows: list[QueryRow], source: ImageSource
) -> list[QueryResult]:
    await warm_up(context)
    results: list[QueryResult] = []
    for number, row in enumerate(rows, start=1):
        image = await image_for(row, source)
        results.append(await run_search(context, row, number, image))
    return results


async def run(args: argparse.Namespace) -> str:
    settings = tuned_settings(load_local_settings(), args.parser_model, args.parser_reasoning)
    rows = choose_rows(args.queries, args.split, args.replay, args.slices)
    run_id = uuid4().hex[:RUN_ID_CHARS]
    async with open_deps(settings) as deps:
        await ensure_budget_available(deps.pool, settings)
        if args.cache == CACHE_ON:
            await flush_cache(settings)
        context = RunContext(deps, cast(SearchConfig, args.config), args.cache == CACHE_ON, run_id)
        with HttpDownloader(ABO_CACHE_DIR) as downloader:
            results = await execute(context, rows, await open_image_source(downloader))
        trace_ids: list[str] = []
        for result in results:
            trace_ids.append(result.trace_id)
        costs = await trace_costs(deps.pool, trace_ids)
        ensure_no_budget_stops(costs)
        rates = await call_rates(deps.pool, trace_ids)
    costed = apply_costs(results, costs)
    info = RunInfo(
        run_id,
        utc_today().isoformat(),
        commit_hash(),
        args.config,
        args.split,
        args.cache,
        args.replay,
        slices=args.slices,
    )
    record = build_eval_run(info, settings, costed, rates)
    save_run(run_path(RUNS_DIR, run_id), record, costed)
    append_rows(args.results, format_results_rows(record))
    return run_id
