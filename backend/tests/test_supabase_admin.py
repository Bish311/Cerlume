import json

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import SupabaseAdminFailure
from app.core.supabase_admin import HttpSupabaseAdmin

USER_ID = "00000000-0000-4000-8000-0000000000d2"
PASSWORD = "bishwayan2-demo-password"
SERVICE_KEY = "bish1-service-key"
SERVER_ERROR = 500
OK_STATUS = 200


async def test_set_password_puts_to_admin_endpoint(settings: Settings) -> None:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(OK_STATUS, json={})

    keyed = settings.model_copy(update={"supabase_service_role_key": SERVICE_KEY})
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        await HttpSupabaseAdmin(keyed, client).set_password(USER_ID, PASSWORD)
    request = seen[0]
    assert request.method == "PUT"
    assert str(request.url) == f"http://localhost:54321/auth/v1/admin/users/{USER_ID}"
    assert request.headers["Authorization"] == f"Bearer {SERVICE_KEY}"
    assert json.loads(request.content) == {"password": PASSWORD}


async def test_error_status_raises_admin_failure(settings: Settings) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(SERVER_ERROR)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(SupabaseAdminFailure):
            await HttpSupabaseAdmin(settings, client).set_password(USER_ID, PASSWORD)
