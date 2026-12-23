import re

from app.search.query_parser import ordered_bounds
from app.search.schemas import ParsedQuery

CENTS_PER_DOLLAR = 100
CENT_DIGITS = 2
NUMBER = r"((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)"
CUT_SHORT = r"(?!\w|[.,]\d|\s+\d{3}\b|\s*(?:thousand|grand|hundred|k)\b)"
AMOUNT = rf"(?:\$\s?{NUMBER}{CUT_SHORT}|{NUMBER}\s*dollars?\b)"
NOT_NEGATED = r"\b(?<!\bno )(?<!\bnot )(?<!\bnothing )"
BETWEEN_PRICES = re.compile(rf"\bbetween\s+{AMOUNT}\s+and\s+{AMOUNT}", re.IGNORECASE)
NEGATION = re.compile(
    r"\b(?:no|not|nothing|never|without|cannot|dont|cant|wont)\b|n['\u2019]t\b", re.IGNORECASE
)
MIN_PRICE = re.compile(rf"\b(?:over|above|more\s+than|at\s+least)\s+{AMOUNT}", re.IGNORECASE)
MAX_PRICE = re.compile(
    rf"{NOT_NEGATED}(?:under|below|less\s+than|up\s+to)\s+{AMOUNT}", re.IGNORECASE
)


def amount_cents(match: re.Match[str], first_group: int) -> int:
    written = match.group(first_group) or match.group(first_group + 1)
    dollars, _, cents = written.replace(",", "").partition(".")
    return int(dollars) * CENTS_PER_DOLLAR + int(cents.ljust(CENT_DIGITS, "0"))


def single_bound(pattern: re.Pattern[str], text: str) -> int | None:
    match = pattern.search(text)
    return None if match is None else amount_cents(match, 1)


def minimum_bound(text: str) -> int | None:
    match = MIN_PRICE.search(text)
    if match is None or NEGATION.search(text, 0, match.start()):
        return None
    return amount_cents(match, 1)


def price_only_query(text: str) -> ParsedQuery | None:
    between = BETWEEN_PRICES.search(text)
    if between is None:
        low, high = minimum_bound(text), single_bound(MAX_PRICE, text)
    else:
        low, high = amount_cents(between, 1), amount_cents(between, 3)
    low, high = ordered_bounds(low, high)
    if low is None and high is None:
        return None
    return ParsedQuery(text=text, price_min_cents=low, price_max_cents=high)
