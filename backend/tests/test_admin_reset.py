import asyncpg
import pytest

from app.catalog.repo import list_image_keys
from app.core.config import Settings
from app.core.errors import SupabaseAdminFailure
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
        await api.deps.storage.put(key, b"x", "image/webp")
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
    assert response.json() == {"deleted_products": 2, "deleted_orphans": 1}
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
    assert len(remaining) == len((*DEMO_KEYS, ADMIN_KEY, ORPHAN_KEY))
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
    assert response.status_code == BAD_GATEWAY
