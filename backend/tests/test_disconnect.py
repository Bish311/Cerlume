import asyncio
import gc
import logging
from collections.abc import MutableMapping
from typing import Any

import asyncpg
import httpx
import pytest

from app.core.config import Settings
from tests.api_support import UPLOAD_PATH, Api, api_client, demo_headers, upload_form
from tests.db import RedisClient
from tests.ingest_support import SlowEmbedLlm, enrich_script, enrichment, make_image

Message = MutableMapping[str, Any]
SETTLE_TIMEOUT_S = 5
RUN_LIMIT_S = 20
LOGGERS = ("app.core.sse", "app.core.logging", "asyncio")


def others_pending() -> bool:
    current = asyncio.current_task()
    pending = False
    for task in asyncio.all_tasks():
        if task is not current and not task.done():
            pending = True
    return pending


async def settle() -> None:
    async with asyncio.timeout(SETTLE_TIMEOUT_S):
        while others_pending():
            await asyncio.sleep(0)
    gc.collect()


def upload_scope(headers: list[tuple[bytes, bytes]]) -> dict[str, Any]:
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": UPLOAD_PATH,
        "raw_path": UPLOAD_PATH.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": headers,
        "client": ("127.0.0.1", 50000),
        "server": ("test", 80),
    }


def encode_upload() -> tuple[bytes, list[tuple[bytes, bytes]]]:
    files = {"image": ("table.png", make_image((1, 2, 3)), "image/png")}
    request = httpx.Request(
        "POST",
        f"http://test{UPLOAD_PATH}",
        files=files,
        data=upload_form(),
        headers=demo_headers(),
    )
    body = request.read()
    headers: list[tuple[bytes, bytes]] = []
    for name, value in request.headers.raw:
        headers.append((name.lower(), value))
    return body, headers


async def drop_after_embed_starts(api: Api, llm: SlowEmbedLlm) -> list[Message]:
    body, headers = encode_upload()
    sent: list[Message] = []
    delivered = False

    async def receive() -> Message:
        nonlocal delivered
        if not delivered:
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}
        await llm.started.wait()
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        sent.append(message)

    scope = upload_scope(headers)
    await asyncio.wait_for(api.app(scope, receive, send), timeout=RUN_LIMIT_S)
    return sent


async def test_disconnect_cancels_embed_and_logs_no_error(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient, caplog: pytest.LogCaptureFixture
) -> None:
    llm = SlowEmbedLlm(enrich_script(enrichment()))
    for name in LOGGERS:
        logging.getLogger(name).addHandler(caplog.handler)
    caplog.set_level(logging.INFO)
    try:
        async with api_client(settings, pool, llm) as api:
            await drop_after_embed_starts(api, llm)
            gc.collect()
            await settle()
            gc.collect()
            await settle()
    finally:
        for name in LOGGERS:
            logging.getLogger(name).removeHandler(caplog.handler)
    assert llm.cancelled
    assert await pool.fetchval("select count(*) from products") == 0
    errors: list[str] = []
    for record in caplog.records:
        if record.levelno >= logging.ERROR:
            errors.append(record.getMessage())
    assert errors == []
