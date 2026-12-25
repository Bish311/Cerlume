from dataclasses import replace
from pathlib import Path

import asyncpg
import pytest

from app.core.config import Settings
from app.core.errors import BudgetExceeded, LlmTimeout, NotFound, StorageFailure
from app.core.logging import get_logger
from scripts.abo_image import build_input, sniff_content_type
from scripts.abo_importer import import_items
from scripts.abo_listings import AboItem
from scripts.abo_report import ImportReport
from scripts.import_abo import count_by_type, env_file_for
from tests.fakes import FakeLlm
from tests.import_support import (
    FakeDownloader,
    Recorder,
    TraceRecordingDownloader,
    abo_item,
    png_for,
)
from tests.ingest_support import RecordingLlm, build_deps, enrich_script, enrichment
from tests.storage_support import all_keys

ITEM_COUNT = 3
PROGRESS_ITEMS = 25
SINGLE = 1
FILES_PER_PRODUCT = 2
COUNT_SQL = "select count(*) from products where source = 'abo'"
TRACE_PREFIX = "import-"
JPEG_HEAD = b"\xff\xd8\xff\xe0 rest"
WEBP_HEAD = b"RIFF\x10\x00\x00\x00WEBPVP8 "
PNG_HEAD = b"\x89PNG\r\n\x1a\n rest"


class BrokenDownloader(FakeDownloader):
    def fetch(self, url: str) -> bytes:
        if url.endswith(".png"):
            return b"not an image"
        return super().fetch(url)


def three_items() -> list[AboItem]:
    return [abo_item(1), abo_item(2), abo_item(3)]


def happy_llm(count: int = ITEM_COUNT) -> FakeLlm:
    outcomes = [enrichment()] * count
    return FakeLlm(enrich_script(*outcomes))


async def abo_rows(pool: asyncpg.Pool) -> int:
    return await pool.fetchval(COUNT_SQL)


async def test_imports_all_items(settings: Settings, pool: asyncpg.Pool) -> None:
    items = three_items()
    report = await import_items(
        build_deps(settings, pool, happy_llm()), items, FakeDownloader(items)
    )
    assert report == ImportReport(3, 0, [])
    assert await abo_rows(pool) == ITEM_COUNT


async def test_second_run_skips_everything_without_calling_the_model(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    items = three_items()
    downloader = FakeDownloader(items)
    await import_items(build_deps(settings, pool, happy_llm()), items, downloader)
    second_llm = FakeLlm()
    report = await import_items(build_deps(settings, pool, second_llm), items, downloader)
    assert report == ImportReport(0, 3, [])
    assert second_llm.calls == []


@pytest.mark.parametrize("error", [StorageFailure("bish1 down"), RuntimeError("bish1 broke")])
async def test_failed_download_is_reported_and_others_import(
    settings: Settings, pool: asyncpg.Pool, error: Exception
) -> None:
    items = three_items()
    downloader = FakeDownloader(items)
    downloader.failures[downloader.url_for(items[1])] = error
    report = await import_items(
        build_deps(settings, pool, happy_llm(2)), items, downloader, concurrency=1
    )
    assert report == ImportReport(2, 0, ["B0Bish2"])
    assert await abo_rows(pool) == ITEM_COUNT - SINGLE


async def test_duplicate_image_counts_as_skipped(settings: Settings, pool: asyncpg.Pool) -> None:
    items = [abo_item(1), abo_item(2, image_number=1)]
    report = await import_items(
        build_deps(settings, pool, happy_llm(2)), items, FakeDownloader(items), concurrency=1
    )
    assert report == ImportReport(1, 1, [])


async def test_not_a_product_is_rejected_not_failed(settings: Settings, pool: asyncpg.Pool) -> None:
    items = [abo_item(1)]
    llm = FakeLlm(enrich_script(enrichment(is_product=False)))
    report = await import_items(build_deps(settings, pool, llm), items, FakeDownloader(items))
    assert report == ImportReport(0, 0, [], [], ["B0Bish1"])
    assert report.failed == []


async def test_import_counts_enrich_timeout_as_failed(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    items = [abo_item(1), abo_item(2)]
    llm = FakeLlm(enrich_script(LlmTimeout("slow"), enrichment()))
    deps = build_deps(settings, pool, llm)
    report = await import_items(deps, items, FakeDownloader(items), concurrency=1)
    assert report == ImportReport(1, 0, ["B0Bish1"])
    assert await abo_rows(pool) == SINGLE
    assert len(await all_keys(deps.storage, "catalog/")) == SINGLE * FILES_PER_PRODUCT


async def test_unsafe_image_is_rejected_not_failed(settings: Settings, pool: asyncpg.Pool) -> None:
    items = [abo_item(1)]
    llm = FakeLlm(enrich_script(enrichment(is_safe=False)))
    report = await import_items(build_deps(settings, pool, llm), items, FakeDownloader(items))
    assert report == ImportReport(0, 0, [], [], ["B0Bish1"])


async def test_unreadable_image_is_rejected_not_failed(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    items = [abo_item(1)]
    report = await import_items(
        build_deps(settings, pool, happy_llm(1)), items, BrokenDownloader(items)
    )
    assert report == ImportReport(0, 0, [], [], ["B0Bish1"])


async def test_rejections_do_not_stop_the_other_items(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    items = three_items()
    llm = FakeLlm(enrich_script(enrichment(), enrichment(is_product=False), enrichment()))
    report = await import_items(
        build_deps(settings, pool, llm), items, FakeDownloader(items), concurrency=1
    )
    assert report == ImportReport(2, 0, [], [], ["B0Bish2"])


async def test_budget_exceeded_stops_the_run(settings: Settings, pool: asyncpg.Pool) -> None:
    items = three_items()
    llm = FakeLlm(enrich_script(BudgetExceeded("daily budget spent")))
    report = await import_items(
        build_deps(settings, pool, llm), items, FakeDownloader(items), concurrency=1
    )
    assert report.imported == 0
    assert report.failed == []
    assert report.not_attempted == ["B0Bish1", "B0Bish2", "B0Bish3"]
    assert llm.calls == ["enrich"]


async def test_each_item_gets_its_own_trace_id(settings: Settings, pool: asyncpg.Pool) -> None:
    items = [abo_item(1), abo_item(2)]
    llm = RecordingLlm(enrich_script(enrichment(), enrichment()))
    await import_items(build_deps(settings, pool, llm), items, FakeDownloader(items))
    assert len(set(llm.trace_ids)) == len(items)
    for trace in llm.trace_ids:
        assert trace.startswith(TRACE_PREFIX)


async def test_progress_is_logged_every_batch(settings: Settings, pool: asyncpg.Pool) -> None:
    items: list[AboItem] = []
    for number in range(PROGRESS_ITEMS):
        items.append(abo_item(number))
    recorder = Recorder()
    logger = get_logger("scripts.abo_importer")
    logger.addHandler(recorder)
    try:
        await import_items(
            build_deps(settings, pool, happy_llm(PROGRESS_ITEMS)), items, FakeDownloader(items)
        )
    finally:
        logger.removeHandler(recorder)
    assert f"processed {PROGRESS_ITEMS} of {PROGRESS_ITEMS} items" in recorder.messages


def test_content_type_comes_from_magic_numbers() -> None:
    assert sniff_content_type(JPEG_HEAD) == "image/jpeg"
    assert sniff_content_type(PNG_HEAD) == "image/png"
    assert sniff_content_type(WEBP_HEAD) == "image/webp"
    assert sniff_content_type(png_for("bish1")) == "image/png"
    assert sniff_content_type(b"GIF89a") == "application/octet-stream"
    assert sniff_content_type(b"") == "application/octet-stream"


def test_count_by_type_groups_items() -> None:
    sofa = AboItem("B0S", "Bish1 Sofa", None, "SOFA", "img9", {})
    counts = count_by_type([abo_item(1), abo_item(2), sofa])
    assert counts == {"CHAIR": 2, "SOFA": 1}


def test_cloud_target_requires_its_env_file(tmp_path: Path) -> None:
    with pytest.raises(NotFound):
        env_file_for("cloud", tmp_path)
    (tmp_path / "cloud").mkdir()
    (tmp_path / "cloud" / ".env").write_text("DATABASE_URL=x\n", encoding="utf-8")
    assert env_file_for("cloud", tmp_path) == tmp_path / "cloud" / ".env"


def test_local_target_without_env_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(NotFound):
        env_file_for("local", tmp_path)


async def test_trace_id_is_set_before_the_download(settings: Settings, pool: asyncpg.Pool) -> None:
    items = [abo_item(1)]
    downloader = TraceRecordingDownloader(items)
    await import_items(build_deps(settings, pool, happy_llm(1)), items, downloader)
    image_traces = downloader.traces[1:]
    assert len(image_traces) == SINGLE
    assert image_traces[0].startswith(TRACE_PREFIX)


async def test_budget_stop_still_reports_final_progress(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    items = three_items()
    llm = FakeLlm(enrich_script(BudgetExceeded("daily budget spent")))
    recorder = Recorder()
    logger = get_logger("scripts.abo_importer")
    logger.addHandler(recorder)
    try:
        await import_items(
            build_deps(settings, pool, llm), items, FakeDownloader(items), concurrency=1
        )
    finally:
        logger.removeHandler(recorder)
    assert f"processed {ITEM_COUNT} of {ITEM_COUNT} items" in recorder.messages


async def test_insert_race_on_source_counts_as_skipped(
    settings: Settings, pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = [abo_item(1)]
    await import_items(build_deps(settings, pool, happy_llm(1)), first, FakeDownloader(first))
    twin = [replace(abo_item(1), main_image_id="img2")]

    async def never_found(conn: object, source: str, source_id: str) -> None:
        return None

    monkeypatch.setattr("scripts.abo_importer.find_id_by_source", never_found)
    report = await import_items(
        build_deps(settings, pool, happy_llm(1)), twin, FakeDownloader(twin)
    )
    assert report == ImportReport(0, 1, [])
    assert await abo_rows(pool) == SINGLE


def test_imported_items_are_public() -> None:
    assert build_input(abo_item(1), png_for("a"), 1000, 3).visibility == "public"
