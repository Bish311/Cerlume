from datetime import datetime
from typing import Protocol
from uuid import UUID

import httpx
from fastapi import Request
from pydantic import BaseModel

from app.core.auth import AppMetadata
from app.core.config import Settings
from app.core.errors import SupabaseAdminFailure

ADMIN_USERS_PATH = "/auth/v1/admin/users"
ADMIN_TIMEOUT_S = 10.0
NOT_FOUND_STATUS = 404


class AdminUser(BaseModel):
    id: UUID
    email: str | None = None
    created_at: datetime
    email_confirmed_at: datetime | None = None
    app_metadata: AppMetadata = AppMetadata()


class UserPage(BaseModel):
    users: list[AdminUser]


class SupabaseAdmin(Protocol):
    async def set_password(self, user_id: str, password: str) -> None: ...

    async def list_users(self, page: int, per_page: int) -> list[AdminUser]: ...

    async def get_user(self, user_id: UUID) -> AdminUser | None: ...

    async def set_role(self, user_id: UUID, role: str) -> None: ...


class HttpSupabaseAdmin:
    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self._url = settings.supabase_url.rstrip("/") + ADMIN_USERS_PATH
        self._headers = {
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
        }
        self._http = http_client

    async def set_password(self, user_id: str, password: str) -> None:
        await self._send("PUT", f"{self._url}/{user_id}", {"password": password})

    async def list_users(self, page: int, per_page: int) -> list[AdminUser]:
        response = await self._send(
            "GET", self._url, None, {"page": str(page), "per_page": str(per_page)}
        )
        try:
            return UserPage.model_validate_json(response.content).users
        except ValueError as error:
            raise SupabaseAdminFailure("users") from error

    async def get_user(self, user_id: UUID) -> AdminUser | None:
        response = await self._send("GET", f"{self._url}/{user_id}", None, allow_missing=True)
        if response.status_code == NOT_FOUND_STATUS:
            return None
        try:
            return AdminUser.model_validate_json(response.content)
        except ValueError as error:
            raise SupabaseAdminFailure(str(user_id)) from error

    async def set_role(self, user_id: UUID, role: str) -> None:
        await self._send("PUT", f"{self._url}/{user_id}", {"app_metadata": {"role": role}})

    async def _send(
        self,
        method: str,
        url: str,
        body: dict[str, object] | None,
        params: dict[str, str] | None = None,
        allow_missing: bool = False,
    ) -> httpx.Response:
        try:
            response = await self._http.request(
                method,
                url,
                headers=self._headers,
                json=body,
                params=params,
                timeout=ADMIN_TIMEOUT_S,
            )
            if not (allow_missing and response.status_code == NOT_FOUND_STATUS):
                response.raise_for_status()
        except httpx.HTTPError as error:
            raise SupabaseAdminFailure(url) from error
        return response


def get_supabase_admin(request: Request) -> SupabaseAdmin:
    return request.app.state.supabase_admin
