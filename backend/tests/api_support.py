import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import asyncpg
import jwt
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from app.core.auth import TokenVerifier
from app.core.cache import QueryCache, create_redis
from app.core.config import Settings
from app.core.deps import AppDeps, get_deps
from app.core.ratelimit import RateLimiter
from app.core.storage_local import LocalDiskStorage
from app.main import create_app
from tests.db import load_database_env
from tests.fakes import FakeLlm

SECRET = "bish1-test-secret-with-at-least-32-bytes"
ADMIN_ID = UUID("00000000-0000-4000-8000-0000000000a1")
DEMO_ID = UUID("00000000-0000-4000-8000-0000000000d2")
OTHER_DEMO_ID = UUID("00000000-0000-4000-8000-0000000000d3")
WAITLISTED_ID = UUID("00000000-0000-4000-8000-0000000000e4")
FUTURE_EXP = 4_102_444_800
CACHE_TTL_S = 60
BASE_URL = "http://test"
UPLOAD_PATH = "/api/products"
PNG_TYPE = "image/png"


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def read(self) -> float:
        return self.now


@dataclass(frozen=True)
class Frame:
    event: str
    data: dict[str, Any]


@dataclass(frozen=True)
class Api:
    app: FastAPI
    client: AsyncClient
    deps: AppDeps
    clock: FakeClock


def headers_for(user_id: UUID, role: str | None) -> dict[str, str]:
    payload: dict[str, Any] = {"sub": str(user_id), "aud": "authenticated", "exp": FUTURE_EXP}
    if role is not None:
        payload["app_metadata"] = {"role": role}
    return {"Authorization": f"Bearer {jwt.encode(payload, SECRET, algorithm='HS256')}"}


def admin_headers() -> dict[str, str]:
    return headers_for(ADMIN_ID, "admin")


def demo_headers() -> dict[str, str]:
    return headers_for(DEMO_ID, "demo")


def other_demo_headers() -> dict[str, str]:
    return headers_for(OTHER_DEMO_ID, "demo")


def waitlisted_headers() -> dict[str, str]:
    return headers_for(WAITLISTED_ID, None)


def parse_sse(body: str) -> list[Frame]:
    frames: list[Frame] = []
    for block in body.split("\n\n"):
        event = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event = line.removeprefix("event: ")
            if line.startswith("data: "):
                data = line.removeprefix("data: ")
        if event:
            frames.append(Frame(event=event, data=json.loads(data)))
    return frames


def event_names(frames: list[Frame]) -> list[str]:
    names: list[str] = []
    for frame in frames:
        names.append(frame.event)
    return names


def upload_form(title: str = "Bish1 Walnut Side Table") -> dict[str, str]:
    return {"title": title, "price_cents": "12900", "inventory_count": "3", "brand": "Bishwayan2"}


async def post_upload(
    api: Api, image: bytes, headers: dict[str, str], content_type: str = PNG_TYPE
) -> Response:
    files = {"image": ("table.png", image, content_type)}
    return await api.client.post(UPLOAD_PATH, files=files, data=upload_form(), headers=headers)


@asynccontextmanager
async def api_client(settings: Settings, pool: asyncpg.Pool, llm: FakeLlm) -> AsyncGenerator[Api]:
    resolved = settings.model_copy(update={"supabase_jwt_secret": SECRET})
    app = create_app(resolved)
    cache_client = create_redis(load_database_env().test_redis_url)
    clock = FakeClock()
    deps = AppDeps(
        pool=pool,
        llm=llm,
        storage=LocalDiskStorage(resolved.local_storage_dir, resolved.public_image_base_url),
        settings=resolved,
        limiter=RateLimiter(cache_client, clock.read),
        cache=QueryCache(cache_client, CACHE_TTL_S),
    )

    def provide_deps() -> AppDeps:
        return deps

    app.state.deps = deps
    app.state.rate_limiter = deps.limiter
    app.state.token_verifier = TokenVerifier(resolved)
    app.dependency_overrides[get_deps] = provide_deps
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as client:
            yield Api(app=app, client=client, deps=deps, clock=clock)
    finally:
        await cache_client.aclose()
