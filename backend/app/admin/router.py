import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header

from app.admin.service import ResetReport, reset_demo
from app.core.deps import AppDeps, get_deps
from app.core.errors import Unauthorized
from app.core.supabase_admin import SupabaseAdmin, get_supabase_admin

BAD_SECRET = "invalid reset secret"

router = APIRouter(prefix="/admin", tags=["admin"])

Deps = Annotated[AppDeps, Depends(get_deps)]
Admin = Annotated[SupabaseAdmin, Depends(get_supabase_admin)]


def secret_matches(expected: str, given: str | None) -> bool:
    expected = expected.strip()
    if not expected or given is None:
        return False
    return hmac.compare_digest(expected.encode(), given.encode())


@router.post("/reset-demo")
async def reset(
    deps: Deps, admin: Admin, x_reset_secret: Annotated[str | None, Header()] = None
) -> ResetReport:
    if not secret_matches(deps.settings.reset_secret, x_reset_secret):
        raise Unauthorized(BAD_SECRET)
    return await reset_demo(deps, admin)
