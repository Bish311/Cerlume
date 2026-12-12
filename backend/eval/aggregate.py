from app.core.errors import InvalidMetricInput
from eval.metrics import MIN_RELEVANT_GRADE, mrr, ndcg_at_k, recall_at_k
from eval.schemas import ALL_LABEL, SLICES, MetricCi, QueryResult, SliceResult, TraceCost
from eval.stats import bootstrap_ci, percentile

RESULT_K = 10
MEDIAN = 50.0
TAIL = 95.0
QUERIES_PER_BATCH = 1000
EMPTY_CI = MetricCi(mean=0.0, low=0.0, high=0.0)


def is_scored(result: QueryResult) -> bool:
    return max(result.relevant.values(), default=0) >= MIN_RELEVANT_GRADE


def judged_share(result: QueryResult) -> float:
    top = result.ranked[:RESULT_K]
    if not top:
        return 0.0
    known = 0
    for product_id in top:
        if product_id in result.relevant:
            known += 1
    return known / len(top)


def ci_of(values: list[float]) -> MetricCi:
    if not values:
        return EMPTY_CI
    low, high = bootstrap_ci(values)
    return MetricCi(mean=sum(values) / len(values), low=low, high=high)


def cost_per_1k(costs: list[int]) -> int:
    if not costs:
        return 0
    return sum(costs) * QUERIES_PER_BATCH // len(costs)


def apply_costs(results: list[QueryResult], costs: dict[str, TraceCost]) -> list[QueryResult]:
    updated: list[QueryResult] = []
    for result in results:
        found = costs.get(result.trace_id)
        if found is None:
            updated.append(result)
            continue
        changes = {"cost_microusd": found.cost_microusd, "degraded_calls": found.failed_calls}
        updated.append(result.model_copy(update=changes))
    return updated


def total_degraded(results: list[QueryResult]) -> int:
    total = 0
    for result in results:
        total += result.degraded_calls
    return total


def summarize(name: str, results: list[QueryResult]) -> SliceResult:
    if not results:
        raise InvalidMetricInput(f"slice {name} has no results")
    recalls: list[float] = []
    ndcgs: list[float] = []
    mrrs: list[float] = []
    judged: list[float] = []
    latencies: list[float] = []
    costs: list[int] = []
    empty = 0
    for result in results:
        latencies.append(result.latency_ms)
        costs.append(result.cost_microusd)
        if not result.ranked:
            empty += 1
        if is_scored(result):
            recalls.append(recall_at_k(result.ranked, result.relevant, RESULT_K))
            ndcgs.append(ndcg_at_k(result.ranked, result.relevant, RESULT_K))
            mrrs.append(mrr(result.ranked, result.relevant))
            judged.append(judged_share(result))
    return SliceResult(
        slice=name,
        queries=len(results),
        scored=len(recalls),
        recall=ci_of(recalls),
        ndcg=ci_of(ndcgs),
        mrr=ci_of(mrrs),
        judged=sum(judged) / len(judged) if judged else 0.0,
        abstain_rate=empty / len(results),
        p50_ms=percentile(latencies, MEDIAN),
        p95_ms=percentile(latencies, TAIL),
        cost_per_1k_microusd=cost_per_1k(costs),
    )


def summarize_run(
    results: list[QueryResult], label: str = ALL_LABEL
) -> tuple[SliceResult, list[SliceResult]]:
    by_slice: dict[str, list[QueryResult]] = {}
    for result in results:
        by_slice.setdefault(result.slice, []).append(result)
    parts: list[SliceResult] = []
    for name in SLICES:
        if name in by_slice:
            parts.append(summarize(name, by_slice[name]))
    return summarize(label, results), parts
