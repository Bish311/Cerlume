import json
from uuid import UUID

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import SupabaseAdminFailure
from app.core.supabase_admin import HttpSupabaseAdmin

USER_ID = "00000000-0000-4000-8000-0000000000d2"
SERVICE_KEY = "bish1-service-key"
SERVER_ERROR = 500
OK_STATUS = 200
NOT_FOUND = 404


async def test_set_role_sends_service_key_to_admin_endpoint(settings: Settings) -> None:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(OK_STATUS, json={})

    keyed = settings.model_copy(update={"supabase_service_role_key": SERVICE_KEY})
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        await HttpSupabaseAdmin(keyed, client).set_role(UUID(USER_ID), "demo")
    request = seen[0]
    assert str(request.url) == f"http://localhost:54321/auth/v1/admin/users/{USER_ID}"
    assert request.headers["Authorization"] == f"Bearer {SERVICE_KEY}"


async def test_error_status_raises_admin_failure(settings: Settings) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(SERVER_ERROR)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(SupabaseAdminFailure):
            await HttpSupabaseAdmin(settings, client).set_role(UUID(USER_ID), "demo")


def user_json(user_id: str, role: str | None) -> dict[str, object]:
    metadata: dict[str, str] = {} if role is None else {"role": role}
    return {
        "id": user_id,
        "email": "a@example.com",
        "created_at": "2026-12-01T00:00:00Z",
        "app_metadata": metadata,
        "extra": 1,
    }


async def test_list_users_pages_and_parses(settings: Settings) -> None:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(OK_STATUS, json={"users": [user_json(USER_ID, None)]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        users = await HttpSupabaseAdmin(settings, client).list_users(2, 50)
    assert str(seen[0].url) == "http://localhost:54321/auth/v1/admin/users?page=2&per_page=50"
    assert seen[0].method == "GET"
    assert str(users[0].id) == USER_ID
    assert users[0].app_metadata.role is None


async def test_list_users_rejects_malformed_body(settings: Settings) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(OK_STATUS, json={"users": [{"id": "nope"}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(SupabaseAdminFailure):
            await HttpSupabaseAdmin(settings, client).list_users(1, 50)


async def test_get_user_returns_none_on_404(settings: Settings) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(NOT_FOUND)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        user = await HttpSupabaseAdmin(settings, client).get_user(UUID(USER_ID))
    assert user is None


async def test_set_role_puts_app_metadata(settings: Settings) -> None:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(OK_STATUS, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        await HttpSupabaseAdmin(settings, client).set_role(UUID(USER_ID), "demo")
    assert seen[0].method == "PUT"
    assert str(seen[0].url).endswith(f"/auth/v1/admin/users/{USER_ID}")
    assert json.loads(seen[0].content) == {"app_metadata": {"role": "demo"}}


async def test_secret_key_is_sent_only_as_apikey(settings: Settings) -> None:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(OK_STATUS, json={})

    keyed = settings.model_copy(update={"supabase_service_role_key": "sb_secret_abc"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        await HttpSupabaseAdmin(keyed, client).set_role(UUID(USER_ID), "demo")
    assert seen[0].headers["apikey"] == "sb_secret_abc"
    assert "Authorization" not in seen[0].headers
