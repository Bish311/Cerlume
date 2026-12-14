from typing import Annotated

from fastapi import APIRouter, Depends

from app.analytics.schemas import AnalyticsSummary
from app.analytics.service import get_summary
from app.core.auth import require_admin
from app.core.deps import AppDeps, get_deps

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", dependencies=[Depends(require_admin)])
async def read_summary(deps: Annotated[AppDeps, Depends(get_deps)]) -> AnalyticsSummary:
    return await get_summary(deps.pool)
