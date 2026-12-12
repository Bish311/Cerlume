POOL_DEPTH = 10


def pool_candidates(rankings: dict[str, list[str]], seeds: list[str]) -> list[str]:
    pooled: set[str] = set(seeds)
    for ranked in rankings.values():
        pooled.update(ranked[:POOL_DEPTH])
    return sorted(pooled)
