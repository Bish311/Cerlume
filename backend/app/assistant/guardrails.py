import re
from uuid import UUID

from app.assistant.amounts import extract_prices_cents, has_stock_claim
from app.assistant.schemas import ChatMessage, GroundingContext

MAX_HISTORY_TURNS = 10
REF_OPENER = "[[product:"
PRODUCT_REF = re.compile(r"\[\[product:([0-9a-f-]{36})\]\]")
URL_PATTERN = re.compile(r"https?://|\bwww\.", re.IGNORECASE)
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")

__all__ = ["extract_prices_cents", "extract_product_ids", "is_grounded", "trim_history"]


def extract_product_ids(text: str) -> list[UUID]:
    ids: list[UUID] = []
    for raw in PRODUCT_REF.findall(text):
        try:
            ids.append(UUID(raw))
        except ValueError:
            continue
    return ids


def allowed_prices(sentence: str, answer_ids: list[UUID], ctx: GroundingContext) -> set[int]:
    ids = extract_product_ids(sentence) or answer_ids
    if not ids:
        return set(ctx.prices.values())
    allowed: set[int] = set()
    for id in ids:
        allowed.add(ctx.prices[id])
    return allowed


def is_grounded(answer: str, ctx: GroundingContext) -> bool:
    ids = extract_product_ids(answer)
    if len(ids) != answer.count(REF_OPENER) or not set(ids) <= ctx.ids:
        return False
    if has_stock_claim(answer) or URL_PATTERN.search(answer):
        return False
    for sentence in SENTENCE_BREAK.split(answer):
        if not set(extract_prices_cents(sentence)) <= allowed_prices(sentence, ids, ctx):
            return False
    return True


def trim_history(history: list[ChatMessage]) -> list[ChatMessage]:
    return history[-MAX_HISTORY_TURNS * 2 :]
