import argparse
import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from app.core.errors import CerlumeError, NotFound
from app.core.logging import get_logger
from app.core.storage import Storage, build_storage
from scripts.abo_settings import invalid_fields, load_settings
from scripts.import_abo import BACKEND_DIR, ENV_ROOT, TARGETS, Target, env_file_for

DEFAULT_SOURCE = BACKEND_DIR.parents[1] / "cerlume-data" / "images"
KEY_PREFIX = "catalog/"
DEFAULT_TYPE = "application/octet-stream"
CONTENT_TYPES = {".webp": "image/webp", ".jpg": "image/jpeg", ".png": "image/png"}

logger = get_logger(__name__)


@dataclass
class CopyReport:
    uploaded: int = 0
    skipped: int = 0


def content_type_for(key: str) -> str:
    return CONTENT_TYPES.get(Path(key).suffix.lower(), DEFAULT_TYPE)


def source_keys(source: Path) -> list[str]:
    if not source.is_dir():
        raise NotFound(f"image source {source} does not exist")
    keys: list[str] = []
    for path in sorted(source.rglob("*")):
        if path.is_file():
            keys.append(path.relative_to(source).as_posix())
    return keys


async def copy_images(storage: Storage, source: Path, dry_run: bool) -> CopyReport:
    present = set(await storage.list_keys(KEY_PREFIX, datetime.now(UTC)))
    report = CopyReport()
    for key in source_keys(source):
        if key in present:
            report.skipped += 1
        elif dry_run:
            logger.info("would upload %s", key)
            report.uploaded += 1
        else:
            data = await asyncio.to_thread((source / key).read_bytes)
            await storage.put(key, data, content_type_for(key))
            report.uploaded += 1
    return report


async def run(target: Target, source: Path, dry_run: bool) -> CopyReport:
    storage = build_storage(load_settings(env_file_for(target, ENV_ROOT)))
    await storage.open()
    try:
        return await copy_images(storage, source, dry_run)
    finally:
        await storage.aclose()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="copy_images")
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = asyncio.run(run(args.target, args.source, args.dry_run))
    except (CerlumeError, BotoCoreError, ClientError) as error:
        logger.error("copy aborted: %s", error)
        return 1
    except ValidationError as error:
        logger.error("invalid settings, check these fields: %s", invalid_fields(error))
        return 1
    logger.info(
        "uploaded %d, skipped %d, dry run %s", report.uploaded, report.skipped, args.dry_run
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
