from typing import Annotated

from fastapi import APIRouter, Depends

from app.catalog.schemas import DepartmentList
from app.catalog.service_view import read_departments
from app.core.auth import AuthUser, optional_user
from app.core.deps import AppDeps, get_deps

router = APIRouter(prefix="/departments", tags=["departments"])

Deps = Annotated[AppDeps, Depends(get_deps)]
Viewer = Annotated[AuthUser | None, Depends(optional_user)]


@router.get("")
async def list_departments(deps: Deps, viewer: Viewer) -> DepartmentList:
    return await read_departments(deps, viewer)
