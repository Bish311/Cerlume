import asyncio
from collections.abc import Awaitable
from uuid import uuid4

from app.catalog.repo import find_id_by_source
from app.core.deps import AppDeps
from app.core.errors import (
    BudgetExceeded,
    CerlumeError,
    DuplicateImage,
    DuplicateSource,
    NotAProduct,
    UnsupportedImage,
)
from app.core.logging import get_logger, trace_id_var
from app.ingestion.graph import run_ingest
from app.ingestion.schemas import IngestInput
from scripts.abo_download import Downloader, image_url, images_index
from scripts.abo_image import sniff_content_type
from scripts.abo_listings import AboItem
from scripts.abo_report import ImportReport
from scripts.abo_select import price_and_stock

IMPORT_CONCURRENCY = 8
PROGRESS_EVERY = 25
SOURCE = "abo"
TRACE_HEX_CHARS = 8
logger = get_logger(__name__)


class Importer:
    def __init__(
        self, deps: AppDeps, downloader: Downloader, index: dict[str, str], total: int
    ) -> None:
        self.deps = deps
        self.downloader = downloader
        self.index = index
        self.total = total
        self.report = ImportReport()
        self.out_of_budget = asyncio.Event()
        self.processed = 0

    async def handle(self, item: AboItem, gate: asyncio.Semaphore) -> None:
        async with gate:
            if self.out_of_budget.is_set():
                self.report.not_attempted.append(item.item_id)
            else:
                await self.guarded(item)
            self.processed += 1
            if self.processed % PROGRESS_EVERY == 0 or self.processed == self.total:
                logger.info("processed %d of %d items", self.processed, self.total)

    async def guarded(self, item: AboItem) -> None:
        trace_id_var.set(f"import-{item.item_id}-{uuid4().hex[:TRACE_HEX_CHARS]}")
        try:
            await self.attempt(item)
        except BudgetExceeded:
            self.out_of_budget.set()
            self.report.not_attempted.append(item.item_id)
            logger.warning("daily budget spent, stopping at %s", item.item_id)
        except (DuplicateImage, DuplicateSource):
            self.report.skipped += 1
        except (NotAProduct, UnsupportedImage) as error:
            self.report.rejected.append(item.item_id)
            logger.info("rejected %s: %s", item.item_id, error.code)
        except CerlumeError as error:
            self.report.failed.append(item.item_id)
            logger.warning("failed %s: %s: %s", item.item_id, error.code, error)
        except Exception:
            self.report.failed.append(item.item_id)
            logger.exception("unexpected error importing %s", item.item_id)

    async def attempt(self, item: AboItem) -> None:
        if await find_id_by_source(self.deps.pool, SOURCE, item.item_id) is not None:
            self.report.skipped += 1
            return
        url = image_url(self.index, item.main_image_id)
        image = await asyncio.to_thread(self.downloader.fetch, url)
        price, stock = price_and_stock(item.item_id)
        data = IngestInput(
            image=image,
            content_type=sniff_content_type(image),
            title=item.title,
            brand=item.brand,
            price_cents=price,
            inventory_count=stock,
            source=SOURCE,
            source_id=item.item_id,
            known=item.known,
        )
        async for _ in run_ingest(self.deps, data, "create"):
            pass
        self.report.imported += 1


async def import_items(
    deps: AppDeps,
    items: list[AboItem],
    downloader: Downloader,
    concurrency: int = IMPORT_CONCURRENCY,
) -> ImportReport:
    index = await asyncio.to_thread(images_index, downloader)
    importer = Importer(deps, downloader, index, len(items))
    gate = asyncio.Semaphore(concurrency)
    jobs: list[Awaitable[None]] = []
    for item in items:
        jobs.append(importer.handle(item, gate))
    await asyncio.gather(*jobs)
    return importer.report
