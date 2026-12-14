from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.admin.waitlist import WaitlistEntry, approve, list_waitlist
from app.core.auth import require_admin
from app.core.supabase_admin import SupabaseAdmin, get_supabase_admin

router = APIRouter(prefix="/admin/waitlist", tags=["admin"], dependencies=[Depends(require_admin)])

Admin = Annotated[SupabaseAdmin, Depends(get_supabase_admin)]


@router.get("")
async def waitlist(admin: Admin) -> list[WaitlistEntry]:
    return await list_waitlist(admin)


@router.post("/{user_id}/approve", status_code=status.HTTP_204_NO_CONTENT)
async def approve_user(user_id: UUID, admin: Admin) -> None:
    await approve(admin, user_id)
