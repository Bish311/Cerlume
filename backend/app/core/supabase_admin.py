from typing import Protocol

import httpx
from fastapi import Request

from app.core.config import Settings
from app.core.errors import SupabaseAdminFailure

ADMIN_USERS_PATH = "/auth/v1/admin/users/"
ADMIN_TIMEOUT_S = 10.0


class SupabaseAdmin(Protocol):
    async def set_password(self, user_id: str, password: str) -> None: ...


class HttpSupabaseAdmin:
    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self._url = settings.supabase_url.rstrip("/") + ADMIN_USERS_PATH
        self._headers = {
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
        }
        self._http = http_client

    async def set_password(self, user_id: str, password: str) -> None:
        try:
            response = await self._http.put(
                self._url + user_id,
                headers=self._headers,
                json={"password": password},
                timeout=ADMIN_TIMEOUT_S,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise SupabaseAdminFailure(user_id) from error


def get_supabase_admin(request: Request) -> SupabaseAdmin:
    return request.app.state.supabase_admin
