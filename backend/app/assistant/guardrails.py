import re
from uuid import UUID

from app.assistant.schemas import ChatMessage, GroundingContext

MAX_HISTORY_TURNS = 10
CENTS_PER_DOLLAR = 100
REF_OPENER = "[[product:"
PRODUCT_REF = re.compile(r"\[\[product:([0-9a-f-]{36})\]\]")
PRICE_PATTERN = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d{2}))?")


def extract_product_ids(text: str) -> list[UUID]:
    ids: list[UUID] = []
    for raw in PRODUCT_REF.findall(text):
        try:
            ids.append(UUID(raw))
        except ValueError:
            continue
    return ids


def extract_prices_cents(text: str) -> list[int]:
    prices: list[int] = []
    for dollars, cents in PRICE_PATTERN.findall(text):
        prices.append(int(dollars.replace(",", "")) * CENTS_PER_DOLLAR + int(cents or 0))
    return prices


def is_grounded(answer: str, ctx: GroundingContext) -> bool:
    ids = extract_product_ids(answer)
    if len(ids) != answer.count(REF_OPENER):
        return False
    if not set(ids) <= ctx.ids:
        return False
    return set(extract_prices_cents(answer)) <= ctx.prices_cents


def trim_history(history: list[ChatMessage]) -> list[ChatMessage]:
    return history[-MAX_HISTORY_TURNS * 2 :]
