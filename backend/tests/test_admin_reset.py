from dataclasses import replace

import asyncpg
import pytest

from app.catalog.repo import list_image_keys
from app.core.config import Settings
from app.core.deps import AppDeps, get_deps
from app.core.storage import Storage
from tests.api_support import ADMIN_ID, DEMO_ID, Api, api_client
from tests.db import insert_fixture_product
from tests.fakes import FakeLlm

RESET_PATH = "/api/admin/reset-demo"
SECRET = "bish1-reset-secret"
SECRET_HEADER = "X-Reset-Secret"
DEMO_KEYS = ("catalog/demo-one.webp", "catalog/demo-two.webp")
ADMIN_KEY = "catalog/admin-one.webp"
ORPHAN_KEY = "catalog/orphan.webp"
OK_STATUS = 200
UNAUTHORIZED = 401
SEEDED_PRODUCTS = 3
SEEDED_FILES = 4
DELETED_PRODUCTS = 2
DELETED_ORPHANS = 1
BLANK_SECRET = "   "
STORED_BYTES = b"x"
STORED_TYPE = "image/webp"


def reset_settings(settings: Settings, secret: str = SECRET) -> Settings:
    return settings.model_copy(update={"reset_secret": secret})


async def seed(api: Api, pool: asyncpg.Pool) -> None:
    for key in (*DEMO_KEYS, ADMIN_KEY, ORPHAN_KEY):
        await api.deps.storage.put(key, STORED_BYTES, STORED_TYPE)
    for key in DEMO_KEYS:
        await insert_fixture_product(pool, created_by=DEMO_ID, visibility="private", image_key=key)
    await insert_fixture_product(pool, created_by=ADMIN_ID, image_key=ADMIN_KEY)


async def test_reset_deletes_private_only(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool)
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: SECRET})
        remaining = await api.deps.storage.list_keys("catalog/")
        kept = await list_image_keys(pool)
    assert response.status_code == OK_STATUS
    assert response.json() == {
        "deleted_products": DELETED_PRODUCTS,
        "deleted_orphans": DELETED_ORPHANS,
    }
    assert remaining == [ADMIN_KEY]
    assert kept == {ADMIN_KEY}


async def test_reset_keeps_a_public_row_made_by_a_demo_user(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool)
        await insert_fixture_product(pool, created_by=DEMO_ID, image_key="catalog/public-demo.webp")
        await api.client.post(RESET_PATH, headers={SECRET_HEADER: SECRET})
        kept = await list_image_keys(pool)
    assert kept == {ADMIN_KEY, "catalog/public-demo.webp"}


@pytest.mark.parametrize("headers", [{SECRET_HEADER: "wrong"}, {}])
async def test_bad_secret_is_rejected_without_deleting(
    settings: Settings, pool: asyncpg.Pool, headers: dict[str, str]
) -> None:
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool)
        response = await api.client.post(RESET_PATH, headers=headers)
        remaining = await api.deps.storage.list_keys("catalog/")
        kept = await list_image_keys(pool)
    assert response.status_code == UNAUTHORIZED
    assert len(remaining) == SEEDED_FILES
    assert len(kept) == SEEDED_PRODUCTS


async def test_unset_secret_never_matches(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(reset_settings(settings, secret=""), pool, FakeLlm()) as api:
        await seed(api, pool)
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: ""})
        kept = await list_image_keys(pool)
    assert response.status_code == UNAUTHORIZED
    assert len(kept) == SEEDED_PRODUCTS


async def test_blank_secret_never_authorizes(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(reset_settings(settings, secret=BLANK_SECRET), pool, FakeLlm()) as api:
        await seed(api, pool)
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: BLANK_SECRET})
        kept = await list_image_keys(pool)
    assert response.status_code == UNAUTHORIZED
    assert len(kept) == SEEDED_PRODUCTS


class ListingRaceStorage:
    def __init__(self, inner: Storage, pool: asyncpg.Pool) -> None:
        self.inner = inner
        self.pool = pool

    async def list_keys(self, prefix: str) -> list[str]:
        keys = await self.inner.list_keys(prefix)
        await insert_fixture_product(self.pool, created_by=ADMIN_ID, image_key=ORPHAN_KEY)
        return keys

    async def delete(self, key: str) -> None:
        await self.inner.delete(key)


async def test_upload_committed_during_listing_keeps_its_image(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool)
        racing = replace(api.deps, storage=ListingRaceStorage(api.deps.storage, pool))

        def provide_racing() -> AppDeps:
            return racing

        api.app.dependency_overrides[get_deps] = provide_racing
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: SECRET})
        remaining = await api.deps.storage.list_keys("catalog/")
    assert response.status_code == OK_STATUS
    assert response.json()["deleted_orphans"] == 0
    assert ORPHAN_KEY in remaining
