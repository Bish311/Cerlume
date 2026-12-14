from uuid import UUID

import asyncpg

from app.core.config import Settings
from scripts.abo_importer import ImportReport, import_items
from tests.api_support import admin_headers, api_client, event_names, parse_sse, post_upload
from tests.chat_support import answer_turn, tool_turn
from tests.db import RedisClient
from tests.fakes import FakeLlm
from tests.import_support import FakeDownloader, abo_item
from tests.ingest_support import enrich_script, enrichment, make_image
from tests.search_support import hit_ids, post_search

OK_STATUS = 200
CHAT_PATH = "/api/chat"
PRODUCT_COLOUR = (40, 90, 160)


async def test_upload_then_fetch(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        upload = await post_upload(api, make_image(PRODUCT_COLOUR), admin_headers())
        done = parse_sse(upload.text)[-1]
        listing = await api.client.get("/api/products")
    page = listing.json()
    assert listing.status_code == OK_STATUS
    assert done.event == "done"
    assert page["total"] == 1
    assert UUID(page["items"][0]["id"]) == UUID(done.data["product_id"])
    assert page["items"][0]["title"] == "Bish1 Walnut Side Table"


async def test_imported_abo_items_are_listed(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    items = [abo_item(1), abo_item(2)]
    llm = FakeLlm(enrich_script(enrichment(), enrichment()))
    async with api_client(settings, pool, llm) as api:
        report = await import_items(api.deps, items, FakeDownloader(items))
        listing = await api.client.get("/api/products")
    page = listing.json()
    titles: set[str] = set()
    for entry in page["items"]:
        titles.add(entry["title"])
    assert report == ImportReport(2, 0, [])
    assert page["total"] == len(items)
    assert titles == {"Bish1 Walnut Chair", "Bish2 Walnut Chair"}


async def test_upload_then_search_by_title_finds_it_first(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        upload = await post_upload(api, make_image(PRODUCT_COLOUR), admin_headers())
        done = parse_sse(upload.text)[-1]
        found = await post_search(api, {"text": "Bish1 Walnut Side Table"})
    assert found.status_code == OK_STATUS
    assert hit_ids(found.json())[0] == done.data["product_id"]


async def test_upload_then_chat_cites_the_uploaded_product(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        upload = await post_upload(api, make_image(PRODUCT_COLOUR), admin_headers())
        product_id = UUID(parse_sse(upload.text)[-1].data["product_id"])
        llm.tool_turns = [tool_turn(product_id), answer_turn(f"Try [[product:{product_id}]].")]
        chat = await api.client.post(CHAT_PATH, json={"message": "any side tables?"})
    frames = parse_sse(chat.text)
    assert chat.status_code == OK_STATUS
    assert event_names(frames) == ["status", "answer", "done"]
    assert frames[1].data == {"text": f"Try [[product:{product_id}]]."}
