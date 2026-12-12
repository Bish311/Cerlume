import asyncio
from collections.abc import Sequence

from pydantic import ValidationError

from app.core.errors import CerlumeError
from app.core.logging import get_logger
from eval.cli_args import parse_args
from eval.session import run
from scripts.abo_settings import invalid_fields

logger = get_logger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        run_id = asyncio.run(run(args))
    except CerlumeError as error:
        logger.error("eval aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    logger.info("run %s appended to %s", run_id, args.results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
