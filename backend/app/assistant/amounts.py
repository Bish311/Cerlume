import re

CENTS_PER_DOLLAR = 100
CENT_DIGITS = 2
THOUSAND = 1000
NUMBER = r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?([kK](?![a-zA-Z]))?"
CURRENCY_WORDS = r"(?:dollars?|euros?|rupees?|bucks|usd|eur|gbp|inr)"
SYMBOL_PRICE = re.compile(r"[$\uff04\u20ac\u00a3\u20b9]\s*" + NUMBER)
CODE_PRICE = re.compile(r"\b(?:usd|eur|gbp|inr|rs\.?)\s*" + NUMBER, re.IGNORECASE)
TRAILING_PRICE = re.compile(NUMBER + r"\s*[\u20ac\u00a3\u20b9$](?!\s*\d)", re.IGNORECASE)
WORD_PRICE = re.compile(NUMBER + r"\s*" + CURRENCY_WORDS + r"\b", re.IGNORECASE)
PRICE_PATTERNS = (SYMBOL_PRICE, CODE_PRICE, WORD_PRICE, TRAILING_PRICE)
STOCK_CLAIM = re.compile(
    r"\b\d+\s+(?:\w+\s+)?(?:left|in stock|remaining)\b"
    r"|\b\d+\s+available\b(?![ \t]+\w)"
    r"|\bin stock:?\s*\d+"
    r"|\b\d+\s+units?\b",
    re.IGNORECASE,
)


def to_cents(whole: str, fraction: str, thousands: str) -> int:
    cents = int((fraction + "0" * CENT_DIGITS)[:CENT_DIGITS])
    total = int(whole.replace(",", "")) * CENTS_PER_DOLLAR + cents
    return total * THOUSAND if thousands else total


def extract_prices_cents(text: str) -> list[int]:
    prices: list[int] = []
    for pattern in PRICE_PATTERNS:
        for whole, fraction, thousands in pattern.findall(text):
            prices.append(to_cents(whole, fraction, thousands))
    return prices


def has_stock_claim(text: str) -> bool:
    return STOCK_CLAIM.search(text) is not None
