from dataclasses import replace

import asyncpg
import pytest

from app.catalog.repo import list_image_keys
from app.core.config import Settings
from app.core.deps import AppDeps, get_deps
from app.core.errors import SupabaseAdminFailure
from app.core.storage import Storage
from app.core.supabase_admin import get_supabase_admin
from tests.api_support import ADMIN_ID, DEMO_ID, Api, api_client
from tests.db import insert_fixture_product
from tests.fakes import FakeLlm

RESET_PATH = "/api/admin/reset-demo"
SECRET = "bish1-reset-secret"
SECRET_HEADER = "X-Reset-Secret"
DEMO_PASSWORD = "bishwayan2-demo-password"
DEMO_KEYS = ("catalog/demo-one.webp", "catalog/demo-two.webp")
ADMIN_KEY = "catalog/admin-one.webp"
ORPHAN_KEY = "catalog/orphan.webp"
OK_STATUS = 200
UNAUTHORIZED = 401
BAD_GATEWAY = 502
SEEDED_PRODUCTS = 3
SEEDED_FILES = 4
DELETED_PRODUCTS = 2
DELETED_ORPHANS = 1
SERVER_ERROR = 500
BLANK_SECRET = "   "
STORED_BYTES = b"x"
STORED_TYPE = "image/webp"


class FakeSupabaseAdmin:
    def __init__(self, failure: SupabaseAdminFailure | None = None) -> None:
        self.calls: list[tuple[str, str]] = []
        self.failure = failure

    async def set_password(self, user_id: str, password: str) -> None:
        self.calls.append((user_id, password))
        if self.failure is not None:
            raise self.failure


def reset_settings(settings: Settings, secret: str = SECRET) -> Settings:
    return settings.model_copy(
        update={
            "reset_secret": secret,
            "demo_user_id": str(DEMO_ID),
            "demo_password": DEMO_PASSWORD,
        }
    )


async def seed(api: Api, pool: asyncpg.Pool, fake: FakeSupabaseAdmin) -> None:
    def provide_admin() -> FakeSupabaseAdmin:
        return fake

    api.app.dependency_overrides[get_supabase_admin] = provide_admin
    for key in (*DEMO_KEYS, ADMIN_KEY, ORPHAN_KEY):
        await api.deps.storage.put(key, STORED_BYTES, STORED_TYPE)
    for key in DEMO_KEYS:
        await insert_fixture_product(pool, created_by=DEMO_ID, image_key=key)
    await insert_fixture_product(pool, created_by=ADMIN_ID, image_key=ADMIN_KEY)


async def test_reset_removes_demo_data_and_orphans(settings: Settings, pool: asyncpg.Pool) -> None:
    fake = FakeSupabaseAdmin()
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool, fake)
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
    assert fake.calls == [(str(DEMO_ID), DEMO_PASSWORD)]


@pytest.mark.parametrize("headers", [{SECRET_HEADER: "wrong"}, {}])
async def test_bad_secret_is_rejected_without_deleting(
    settings: Settings, pool: asyncpg.Pool, headers: dict[str, str]
) -> None:
    fake = FakeSupabaseAdmin()
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool, fake)
        response = await api.client.post(RESET_PATH, headers=headers)
        remaining = await api.deps.storage.list_keys("catalog/")
        kept = await list_image_keys(pool)
    assert response.status_code == UNAUTHORIZED
    assert len(remaining) == SEEDED_FILES
    assert len(kept) == SEEDED_PRODUCTS
    assert fake.calls == []


async def test_unset_secret_never_matches(settings: Settings, pool: asyncpg.Pool) -> None:
    fake = FakeSupabaseAdmin()
    async with api_client(reset_settings(settings, secret=""), pool, FakeLlm()) as api:
        await seed(api, pool, fake)
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: ""})
        kept = await list_image_keys(pool)
    assert response.status_code == UNAUTHORIZED
    assert len(kept) == SEEDED_PRODUCTS


async def test_password_failure_surfaces_as_bad_gateway(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    fake = FakeSupabaseAdmin(failure=SupabaseAdminFailure("password reset failed"))
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool, fake)
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: SECRET})
        kept = await list_image_keys(pool)
    assert response.status_code == BAD_GATEWAY
    assert kept == {ADMIN_KEY}


async def test_blank_secret_never_authorizes(settings: Settings, pool: asyncpg.Pool) -> None:
    fake = FakeSupabaseAdmin()
    async with api_client(reset_settings(settings, secret=BLANK_SECRET), pool, FakeLlm()) as api:
        await seed(api, pool, fake)
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: BLANK_SECRET})
        kept = await list_image_keys(pool)
    assert response.status_code == UNAUTHORIZED
    assert len(kept) == SEEDED_PRODUCTS


@pytest.mark.parametrize("demo_user_id", ["", "not-a-uuid"])
async def test_bad_demo_user_id_is_a_domain_error(
    settings: Settings, pool: asyncpg.Pool, demo_user_id: str
) -> None:
    fake = FakeSupabaseAdmin()
    broken = reset_settings(settings).model_copy(update={"demo_user_id": demo_user_id})
    async with api_client(broken, pool, FakeLlm()) as api:
        await seed(api, pool, fake)
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: SECRET})
        kept = await list_image_keys(pool)
    assert response.status_code == SERVER_ERROR
    assert response.json()["error"] == "invalid_demo_user"
    assert len(kept) == SEEDED_PRODUCTS
    assert fake.calls == []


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
    fake = FakeSupabaseAdmin()
    async with api_client(reset_settings(settings), pool, FakeLlm()) as api:
        await seed(api, pool, fake)
        racing = replace(api.deps, storage=ListingRaceStorage(api.deps.storage, pool))

        def provide_racing() -> AppDeps:
            return racing

        api.app.dependency_overrides[get_deps] = provide_racing
        response = await api.client.post(RESET_PATH, headers={SECRET_HEADER: SECRET})
        remaining = await api.deps.storage.list_keys("catalog/")
    assert response.status_code == OK_STATUS
    assert response.json()["deleted_orphans"] == 0
    assert ORPHAN_KEY in remaining
