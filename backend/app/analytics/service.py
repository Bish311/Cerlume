from datetime import datetime

from app.analytics.repo import ANALYTICS_DAYS
from app.analytics.repo import get_summary as read_summary
from app.analytics.schemas import AnalyticsSummary
from app.catalog.repo_read import Executor


async def get_summary(
    conn: Executor, days: int = ANALYTICS_DAYS, now: datetime | None = None
) -> AnalyticsSummary:
    return await read_summary(conn, days, now)
