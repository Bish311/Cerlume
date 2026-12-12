import argparse
import asyncio
import dataclasses
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from app.assistant.graph import run_chat_turn
from app.assistant.prompts import PROMPT_VERSION
from app.assistant.schemas import ChatRequest
from app.core.clock import utc_today
from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.errors import BudgetExceeded, CerlumeError
from app.core.logging import get_logger, trace_id_var
from eval.assistant_capture import Capture, RecordingLlm, record_tool_runs, seed_products
from eval.assistant_checks import check_scenario, failed_checks
from eval.assistant_rates import HEADER, RunInfo, format_row, summarize
from eval.assistant_scenario import Scenario, load_scenarios
from eval.cli import commit_hash
from scripts.abo_deps import open_deps
from scripts.abo_settings import invalid_fields, load_settings
from scripts.import_abo import BACKEND_DIR, ENV_ROOT, env_file_for

EVAL_DIR = BACKEND_DIR / "eval"
CONVERSATIONS_PATH = EVAL_DIR / "conversations.jsonl"
RESULTS_PATH = EVAL_DIR / "assistant_results.md"
TARGET = "local"
TRACE_PREFIX = "eval-assistant:"

logger = get_logger(__name__)


async def run_scenario(deps: AppDeps, s: Scenario, capture: Capture) -> dict[str, bool]:
    capture.reset(seed_products(s))
    watched = dataclasses.replace(deps, llm=RecordingLlm(deps.llm, capture))
    trace_id_var.set(f"{TRACE_PREFIX}{s.id}")
    answer = ""
    request = ChatRequest(message=s.message, history=s.history)
    async for kind, data in run_chat_turn(watched, request):
        if kind == "answer":
            answer = str(data["text"])
    return check_scenario(s, answer, capture.calls, capture.ctx, capture.corrected)


async def score_scenario(deps: AppDeps, s: Scenario, capture: Capture) -> dict[str, bool]:
    try:
        return await run_scenario(deps, s, capture)
    except BudgetExceeded:
        raise
    except CerlumeError as error:
        logger.warning("scenario %s failed: %s", s.id, error)
        return failed_checks(s)


async def run(conversations: Path, results: Path, settings: Settings) -> None:
    scenarios = load_scenarios(conversations)
    capture = Capture()
    record_tool_runs(capture)
    rows: list[tuple[Scenario, dict[str, bool]]] = []
    async with open_deps(settings) as deps:
        for s in scenarios:
            rows.append((s, await score_scenario(deps, s, capture)))
    rates = summarize(rows)
    today = utc_today().isoformat()
    info = RunInfo(today, commit_hash(), len(rows), settings.live_model, PROMPT_VERSION)
    line = format_row(info, rates)
    if not results.exists():
        results.write_text(HEADER, encoding="utf-8")
    with results.open("a", encoding="utf-8") as handle:
        handle.write(line)
    logger.info("assistant eval rates: %s", rates)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run_assistant_eval")
    parser.add_argument("--conversations", type=Path, default=CONVERSATIONS_PATH)
    parser.add_argument("--results", type=Path, default=RESULTS_PATH)
    args = parser.parse_args(argv)
    try:
        settings = load_settings(env_file_for(TARGET, ENV_ROOT))
        asyncio.run(run(args.conversations, args.results, settings))
    except CerlumeError as error:
        logger.error("assistant eval aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
