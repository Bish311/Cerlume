from uuid import UUID

import asyncpg

from app.core.config import Settings
from tests.api_support import api_client, demo_headers, parse_sse, post_upload
from tests.db import RedisClient
from tests.fakes import FakeLlm
from tests.ingest_support import enrich_script, enrichment, make_image

OK_STATUS = 200
PRODUCT_COLOUR = (40, 90, 160)


async def test_upload_then_fetch(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        upload = await post_upload(api, make_image(PRODUCT_COLOUR), demo_headers())
        done = parse_sse(upload.text)[-1]
        listing = await api.client.get("/api/products")
    page = listing.json()
    assert listing.status_code == OK_STATUS
    assert done.event == "done"
    assert page["total"] == 1
    assert UUID(page["items"][0]["id"]) == UUID(done.data["product_id"])
    assert page["items"][0]["title"] == "Bish1 Walnut Side Table"
