import io
import os
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from PIL import Image

from app.admin.service import SWEEP_GRACE, reset_demo, sweep_orphans
from app.catalog.service import delete_product
from app.core.auth import AuthUser
from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.errors import StorageFailure
from app.ingestion.images import compress_image
from tests.api_support import DEMO_ID, api_client, demo_headers, parse_sse, post_upload
from tests.db import insert_fixture_product
from tests.fakes import FakeLlm
from tests.ingest_support import (
    build_deps,
    collect,
    encode_png,
    enrich_script,
    enrichment,
    ingest_input,
)
from tests.storage_support import all_keys

PREFIX = "catalog/"
KEY = "catalog/bish1.webp"
CARD_KEY = "catalog/bish1-card.webp"
ORPHAN_KEY = "catalog/orphan.webp"
ORPHAN_CARD_KEY = "catalog/orphan-card.webp"
TYPE = "image/webp"
AGED = SWEEP_GRACE + timedelta(minutes=1)
ORPHAN_FILES = 2


class EmbedRecordingLlm(FakeLlm):
    embedded: bytes | None = None

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        self.embedded = image_webp
        return await super().embed(text, image_webp)


def size_of(data: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(data)) as image:
        assert image.format == "WEBP"
        return image.size


@pytest.mark.parametrize(
    ("source", "stored", "card"),
    [((1600, 1000), (800, 500), (400, 250)), ((96, 64), (96, 64), (96, 64))],
)
async def test_ingest_stores_a_card_copy_and_embeds_the_full_image(
    source: tuple[int, int],
    stored: tuple[int, int],
    card: tuple[int, int],
    settings: Settings,
    pool: asyncpg.Pool,
) -> None:
    image = encode_png(source)
    llm = EmbedRecordingLlm(enrich_script(enrichment()))
    deps = build_deps(settings, pool, llm)
    await collect(deps, ingest_input(image))
    key = await pool.fetchval("select image_key from products")
    card_key = key.removesuffix(".webp") + "-card.webp"
    assert await all_keys(deps.storage, PREFIX) == sorted([key, card_key])
    assert size_of(await deps.storage.get(key)) == stored
    assert size_of(await deps.storage.get(card_key)) == card
    assert llm.embedded == compress_image(image).full_webp
    assert llm.embedded == await deps.storage.get(key)


async def test_a_failed_card_write_leaves_no_product(
    settings: Settings, pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    deps = build_deps(settings, pool, FakeLlm(enrich_script(enrichment())))
    put = deps.storage.put

    async def refuse_cards(key: str, data: bytes, content_type: str) -> str:
        if key.endswith("-card.webp"):
            raise StorageFailure(key)
        return await put(key, data, content_type)

    monkeypatch.setattr(deps.storage, "put", refuse_cards)
    with pytest.raises(StorageFailure):
        await collect(deps, ingest_input(encode_png((900, 900))))
    assert await pool.fetchval("select count(*) from products") == 0


async def test_uploaded_product_reports_its_card_url(
    settings: Settings, pool: asyncpg.Pool, redis: object
) -> None:
    async with api_client(settings, pool, FakeLlm(enrich_script(enrichment()))) as api:
        upload = await post_upload(api, encode_png((900, 900)), demo_headers())
        product_id = parse_sse(upload.text)[-1].data["product_id"]
        response = await api.client.get(f"/api/products/{product_id}", headers=demo_headers())
    product = response.json()
    assert product["card_image_url"] == product["image_url"].removesuffix(".webp") + "-card.webp"


async def stored_pair(deps: AppDeps, pool: asyncpg.Pool, **overrides: object) -> None:
    for key in (KEY, CARD_KEY):
        await deps.storage.put(key, b"x", TYPE)
    await insert_fixture_product(pool, created_by=DEMO_ID, image_key=KEY, **overrides)


def age_all(deps: AppDeps) -> None:
    stamp = (datetime.now(UTC) - AGED).timestamp()
    for path in deps.settings.local_storage_dir.rglob("*.webp"):
        os.utime(path, (stamp, stamp))


@pytest.mark.parametrize("failing", [None, KEY, CARD_KEY])
async def test_delete_removes_each_file_even_when_the_other_fails(
    failing: str | None,
    settings: Settings,
    pool: asyncpg.Pool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deps = build_deps(settings, pool, FakeLlm())
    await stored_pair(deps, pool)
    product_id = await pool.fetchval("select id from products")
    delete = deps.storage.delete

    async def flaky(key: str) -> None:
        if key == failing:
            raise StorageFailure(key)
        await delete(key)

    monkeypatch.setattr(deps.storage, "delete", flaky)
    await delete_product(deps, AuthUser(id=DEMO_ID, role="demo"), product_id)
    assert await all_keys(deps.storage, PREFIX) == ([failing] if failing else [])


async def test_reset_removes_both_files_of_a_private_product(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    deps = build_deps(settings, pool, FakeLlm())
    await stored_pair(deps, pool, visibility="private")
    report = await reset_demo(deps, datetime.now(UTC))
    assert report.deleted_products == 1
    assert await all_keys(deps.storage, PREFIX) == []


async def test_sweep_keeps_a_kept_card_and_removes_an_orphan_card(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    deps = build_deps(settings, pool, FakeLlm())
    await stored_pair(deps, pool)
    for key in (ORPHAN_KEY, ORPHAN_CARD_KEY):
        await deps.storage.put(key, b"x", TYPE)
    age_all(deps)
    assert await sweep_orphans(deps, datetime.now(UTC)) == ORPHAN_FILES
    assert await all_keys(deps.storage, PREFIX) == [CARD_KEY, KEY]
