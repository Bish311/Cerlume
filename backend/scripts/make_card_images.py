import argparse
import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from app.core.errors import CerlumeError, NotFound, UnsupportedImage
from app.core.logging import get_logger
from app.core.storage import Storage, build_storage
from app.core.storage_key import IMAGE_SUFFIX, card_name, is_card
from app.ingestion.images import compress_card
from app.ingestion.store_image import IMAGE_TYPE
from scripts.abo_settings import invalid_fields, load_settings
from scripts.import_abo import ENV_ROOT, TARGETS, Target, env_file_for

KEY_PREFIX = "catalog/"

logger = get_logger(__name__)


@dataclass
class CardReport:
    made: int = 0
    skipped: int = 0
    failed: int = 0


async def make_card(storage: Storage, key: str, report: CardReport) -> None:
    try:
        card = compress_card(await storage.get(key))
    except (NotFound, UnsupportedImage):
        logger.exception("could not read stored image %s", key)
        report.failed += 1
        return
    await storage.put(card_name(key), card, IMAGE_TYPE)
    report.made += 1


async def make_card_images(storage: Storage, dry_run: bool) -> CardReport:
    keys = await storage.list_keys(KEY_PREFIX, datetime.now(UTC))
    present = set(keys)
    report = CardReport()
    for key in keys:
        if not key.endswith(IMAGE_SUFFIX) or is_card(key):
            continue
        if card_name(key) in present:
            report.skipped += 1
        elif dry_run:
            logger.info("would make %s", card_name(key))
            report.made += 1
        else:
            await make_card(storage, key, report)
    return report


async def run(target: Target, dry_run: bool) -> CardReport:
    storage = build_storage(load_settings(env_file_for(target, ENV_ROOT)))
    await storage.open()
    try:
        return await make_card_images(storage, dry_run)
    finally:
        await storage.aclose()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="make_card_images")
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = asyncio.run(run(args.target, args.dry_run))
    except (CerlumeError, BotoCoreError, ClientError) as error:
        logger.error("card images aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    logger.info(
        "made %d, skipped %d, failed %d, dry run %s",
        report.made,
        report.skipped,
        report.failed,
        args.dry_run,
    )
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
