from datetime import datetime
from operator import attrgetter
from uuid import UUID

from pydantic import BaseModel

from app.core.auth import resolve_role
from app.core.errors import NotFound
from app.core.supabase_admin import AdminUser, SupabaseAdmin

PAGE_SIZE = 200
MAX_PAGES = 50
MAX_ENTRIES = 200
APPROVED_ROLE = "demo"
NO_PENDING_USER = "no pending user with that id"


class WaitlistEntry(BaseModel):
    id: UUID
    email: str
    created_at: datetime


def is_pending(user: AdminUser) -> bool:
    if user.email_confirmed_at is None:
        return False
    return resolve_role(user.app_metadata.role) == "waitlisted"


async def list_waitlist(admin: SupabaseAdmin) -> list[WaitlistEntry]:
    pending: list[AdminUser] = []
    for page in range(1, MAX_PAGES + 1):
        users = await admin.list_users(page, PAGE_SIZE)
        for user in users:
            if is_pending(user):
                pending.append(user)
        if not users:
            break
    pending.sort(key=attrgetter("created_at"))
    entries: list[WaitlistEntry] = []
    for user in pending[:MAX_ENTRIES]:
        entries.append(
            WaitlistEntry(id=user.id, email=user.email or "", created_at=user.created_at)
        )
    return entries


async def approve(admin: SupabaseAdmin, user_id: UUID) -> None:
    user = await admin.get_user(user_id)
    if user is None or not is_pending(user):
        raise NotFound(NO_PENDING_USER)
    await admin.set_role(user_id, APPROVED_ROLE)
