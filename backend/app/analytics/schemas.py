from datetime import date

from pydantic import BaseModel


class DayCount(BaseModel):
    day: date
    count: int


class DayTaskCost(BaseModel):
    day: date
    task: str
    cost_microusd: int


class QueryCount(BaseModel):
    query_text: str
    count: int


class AnalyticsSummary(BaseModel):
    searches_per_day: list[DayCount]
    zero_result_rate: float
    latency_p50_ms: int
    latency_p95_ms: int
    cost_per_day: list[DayTaskCost]
    top_zero_result_queries: list[QueryCount]
