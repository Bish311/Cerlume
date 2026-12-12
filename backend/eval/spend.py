import argparse
import asyncio
from collections.abc import Sequence

from app.core.errors import CerlumeError, EvalFailure
from app.core.logging import get_logger
from eval.cli import load_local_settings
from eval.judge import JUDGE_TASK
from eval.label_row import JUDGE_TRACE_PREFIX
from eval.repo import task_spend
from scripts.abo_deps import open_deps

DEFAULT_PLANNED_CALLS = 90

logger = get_logger(__name__)


def projected_microusd(spent_microusd: int, calls: int, planned_calls: int) -> int:
    if calls == 0 or spent_microusd == 0:
        raise EvalFailure(
            "the probe logged no ok judge calls with a cost, so there is nothing to project"
        )
    return spent_microusd * planned_calls // calls


def check_ceiling(projected: int, ceiling_microusd: int) -> None:
    if projected > ceiling_microusd:
        raise EvalFailure(
            f"projected judge cost {projected} is over the ceiling {ceiling_microusd}"
        )


async def measure(planned_calls: int, ceiling_microusd: int) -> int:
    async with open_deps(load_local_settings()) as deps:
        calls, spent = await task_spend(deps.pool, JUDGE_TASK, JUDGE_TRACE_PREFIX)
    projected = projected_microusd(spent, calls, planned_calls)
    logger.info("probe: %d judge calls cost %d microusd", calls, spent)
    logger.info("projection for %d calls: %d microusd", planned_calls, projected)
    check_ceiling(projected, ceiling_microusd)
    return projected


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spend")
    parser.add_argument("--calls", type=int, default=DEFAULT_PLANNED_CALLS)
    parser.add_argument("--ceiling-microusd", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        asyncio.run(measure(args.calls, args.ceiling_microusd))
    except CerlumeError as error:
        logger.error("spend gate failed: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
