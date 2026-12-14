from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

import asyncpg
import pytest

from app.admin.waitlist import MAX_PAGES, list_waitlist
from app.core.auth import AppMetadata
from app.core.config import Settings
from app.core.supabase_admin import AdminUser, SupabaseAdmin, get_supabase_admin
from tests.api_support import (
    Api,
    admin_headers,
    api_client,
    demo_headers,
    waitlisted_headers,
)
from tests.fakes import FakeLlm

LIST_PATH = "/api/admin/waitlist"
OK_STATUS = 200
NO_CONTENT = 204
UNAUTHORIZED = 401
FORBIDDEN = 403
NOT_FOUND = 404
BASE_TIME = datetime(2026, 12, 1, tzinfo=UTC)
NEWEST_ID = UUID("00000000-0000-4000-8000-000000000001")
OLDEST_ID = UUID("00000000-0000-4000-8000-000000000002")
DEMO_USER_ID = UUID("00000000-0000-4000-8000-000000000003")
ADMIN_USER_ID = UUID("00000000-0000-4000-8000-000000000004")
ODD_ROLE_ID = UUID("00000000-0000-4000-8000-000000000005")
UNCONFIRMED_ID = UUID("00000000-0000-4000-8000-000000000006")
UNKNOWN_ID = UUID("00000000-0000-4000-8000-0000000000ff")
MAX_ENTRIES = 200
SERVER_PAGE_SIZE = 2
EXTRA_PENDING = 250


def make_user(user_id: UUID, role: str | None, days: int, confirmed: bool = True) -> AdminUser:
    return AdminUser(
        id=user_id,
        email=f"{user_id.hex[-4:]}@example.com",
        created_at=BASE_TIME + timedelta(days=days),
        email_confirmed_at=BASE_TIME if confirmed else None,
        app_metadata=AppMetadata(role=role),
    )


class FakeAdmin:
    def __init__(self, users: list[AdminUser]) -> None:
        self.users = users
        self.roles_set: list[tuple[UUID, str]] = []

    async def list_users(self, page: int, per_page: int) -> list[AdminUser]:
        start = (page - 1) * per_page
        return self.users[start : start + per_page]

    async def get_user(self, user_id: UUID) -> AdminUser | None:
        for user in self.users:
            if user.id == user_id:
                return user
        return None

    async def set_role(self, user_id: UUID, role: str) -> None:
        self.roles_set.append((user_id, role))

    async def set_password(self, user_id: str, password: str) -> None:
        return None


def seeded_users() -> list[AdminUser]:
    return [
        make_user(NEWEST_ID, None, 5),
        make_user(DEMO_USER_ID, "demo", 3),
        make_user(OLDEST_ID, None, 1),
        make_user(ADMIN_USER_ID, "admin", 2),
        make_user(ODD_ROLE_ID, "banana", 4),
        make_user(UNCONFIRMED_ID, None, 0, confirmed=False),
    ]


def install(api: Api, fake: FakeAdmin) -> None:
    def provide() -> SupabaseAdmin:
        return fake

    api.app.dependency_overrides[get_supabase_admin] = provide


async def test_waitlist_lists_only_roleless_users(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        install(api, FakeAdmin(seeded_users()))
        response = await api.client.get(LIST_PATH, headers=admin_headers())
    assert response.status_code == OK_STATUS
    ids: list[str] = []
    for entry in response.json():
        ids.append(entry["id"])
    assert ids == [str(OLDEST_ID), str(ODD_ROLE_ID), str(NEWEST_ID)]
    assert set(response.json()[0]) == {"id", "email", "created_at"}


async def test_waitlist_is_capped_and_oldest_first(settings: Settings, pool: asyncpg.Pool) -> None:
    users: list[AdminUser] = []
    for index in range(EXTRA_PENDING):
        users.append(make_user(UUID(int=index + 1), None, EXTRA_PENDING - index))
    async with api_client(settings, pool, FakeLlm()) as api:
        install(api, FakeAdmin(users))
        response = await api.client.get(LIST_PATH, headers=admin_headers())
    body = response.json()
    assert len(body) == MAX_ENTRIES
    assert body[0]["id"] == str(UUID(int=EXTRA_PENDING))
    assert body[0]["created_at"] < body[-1]["created_at"]


async def test_approve_sets_demo_role(settings: Settings, pool: asyncpg.Pool) -> None:
    fake = FakeAdmin(seeded_users())
    async with api_client(settings, pool, FakeLlm()) as api:
        install(api, fake)
        response = await api.client.post(
            f"{LIST_PATH}/{OLDEST_ID}/approve", headers=admin_headers()
        )
    assert response.status_code == NO_CONTENT
    assert fake.roles_set == [(OLDEST_ID, "demo")]


async def test_approve_unknown_user_404(settings: Settings, pool: asyncpg.Pool) -> None:
    fake = FakeAdmin(seeded_users())
    async with api_client(settings, pool, FakeLlm()) as api:
        install(api, fake)
        response = await api.client.post(
            f"{LIST_PATH}/{UNKNOWN_ID}/approve", headers=admin_headers()
        )
    assert response.status_code == NOT_FOUND
    assert fake.roles_set == []


@pytest.mark.parametrize("user_id", [DEMO_USER_ID, ADMIN_USER_ID, UNCONFIRMED_ID])
async def test_approve_ineligible_user_404(
    settings: Settings, pool: asyncpg.Pool, user_id: UUID
) -> None:
    fake = FakeAdmin(seeded_users())
    async with api_client(settings, pool, FakeLlm()) as api:
        install(api, fake)
        response = await api.client.post(f"{LIST_PATH}/{user_id}/approve", headers=admin_headers())
    assert response.status_code == NOT_FOUND
    assert fake.roles_set == []


@pytest.mark.parametrize("headers_for_role", [demo_headers, waitlisted_headers])
async def test_waitlist_forbidden_for_non_admin(
    settings: Settings, pool: asyncpg.Pool, headers_for_role: Callable[[], dict[str, str]]
) -> None:
    fake = FakeAdmin(seeded_users())
    async with api_client(settings, pool, FakeLlm()) as api:
        install(api, fake)
        listed = await api.client.get(LIST_PATH, headers=headers_for_role())
        approved = await api.client.post(
            f"{LIST_PATH}/{OLDEST_ID}/approve", headers=headers_for_role()
        )
    assert listed.status_code == FORBIDDEN
    assert approved.status_code == FORBIDDEN
    assert fake.roles_set == []


async def test_waitlist_requires_auth(settings: Settings, pool: asyncpg.Pool) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        install(api, FakeAdmin(seeded_users()))
        listed = await api.client.get(LIST_PATH)
        approved = await api.client.post(f"{LIST_PATH}/{OLDEST_ID}/approve")
    assert listed.status_code == UNAUTHORIZED
    assert approved.status_code == UNAUTHORIZED


class EndlessAdmin(FakeAdmin):
    def __init__(self) -> None:
        super().__init__([])
        self.calls = 0

    async def list_users(self, page: int, per_page: int) -> list[AdminUser]:
        self.calls += 1
        users: list[AdminUser] = []
        for index in range(per_page):
            users.append(make_user(UUID(int=index + 1), "demo", 1))
        return users


async def test_listing_stops_at_the_page_cap() -> None:
    admin = EndlessAdmin()
    entries = await list_waitlist(admin)
    assert entries == []
    assert admin.calls == MAX_PAGES


class SmallPageAdmin(FakeAdmin):
    async def list_users(self, page: int, per_page: int) -> list[AdminUser]:
        return await super().list_users(page, SERVER_PAGE_SIZE)


async def test_listing_reads_past_a_short_page() -> None:
    entries = await list_waitlist(SmallPageAdmin(seeded_users()))
    ids: list[UUID] = []
    for entry in entries:
        ids.append(entry.id)
    assert ids == [OLDEST_ID, ODD_ROLE_ID, NEWEST_ID]
