import re

CENTS_PER_DOLLAR = 100
CENT_DIGITS = 2
NUMBER = r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?"
CURRENCY_WORDS = r"(?:dollars?|euros?|pounds?|rupees?|bucks|usd|eur|gbp|inr)"
SYMBOL_PRICE = re.compile(r"[$\uff04\u20ac\u00a3\u20b9]\s*" + NUMBER)
CODE_PRICE = re.compile(r"\b(?:usd|eur|gbp|inr)\s*" + NUMBER, re.IGNORECASE)
WORD_PRICE = re.compile(NUMBER + r"\s*" + CURRENCY_WORDS + r"\b", re.IGNORECASE)
PRICE_PATTERNS = (SYMBOL_PRICE, CODE_PRICE, WORD_PRICE)
STOCK_CLAIM = re.compile(
    r"\b\d+\s+(?:\w+\s+)?(?:left|in stock|remaining)\b"
    r"|\bin stock:?\s*\d+"
    r"|\b\d+\s+(?:units?|pieces?|items?)\b",
    re.IGNORECASE,
)


def to_cents(whole: str, fraction: str) -> int:
    cents = int((fraction + "0" * CENT_DIGITS)[:CENT_DIGITS])
    return int(whole.replace(",", "")) * CENTS_PER_DOLLAR + cents


def extract_prices_cents(text: str) -> list[int]:
    prices: list[int] = []
    for pattern in PRICE_PATTERNS:
        for whole, fraction in pattern.findall(text):
            prices.append(to_cents(whole, fraction))
    return prices


def has_stock_claim(text: str) -> bool:
    return STOCK_CLAIM.search(text) is not None
