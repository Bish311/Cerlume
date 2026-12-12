import math
import random

from app.core.errors import InvalidMetricInput

MIN_PERCENT = 0.0
MAX_PERCENT = 100.0
CI_LOWER_PCT = 2.5
CI_UPPER_PCT = 97.5
DEFAULT_SEED = 7
DEFAULT_ROUNDS = 1000
MIN_ROUNDS = 1


def percentile(values: list[float], p: float) -> float:
    if not values:
        raise InvalidMetricInput("percentile needs at least one value")
    if not MIN_PERCENT <= p <= MAX_PERCENT:
        raise InvalidMetricInput(f"p must be within {MIN_PERCENT} and {MAX_PERCENT}")
    ordered = sorted(values)
    position = p / MAX_PERCENT * (len(ordered) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def bootstrap_ci(
    per_query: list[float], seed: int = DEFAULT_SEED, rounds: int = DEFAULT_ROUNDS
) -> tuple[float, float]:
    if not per_query:
        raise InvalidMetricInput("bootstrap needs at least one value")
    if rounds < MIN_ROUNDS:
        raise InvalidMetricInput(f"rounds must be at least {MIN_ROUNDS}")
    rng = random.Random(seed)
    size = len(per_query)
    means: list[float] = []
    for _ in range(rounds):
        total = 0.0
        for _ in range(size):
            total += per_query[rng.randrange(size)]
        means.append(total / size)
    return percentile(means, CI_LOWER_PCT), percentile(means, CI_UPPER_PCT)
