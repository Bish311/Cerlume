import asyncio

from pydantic import ValidationError

from app.catalog.schemas import MAX_INT4
from app.core.config import Settings
from app.core.errors import BudgetExceeded, LlmOutputInvalid, LlmTimeout, LlmUnavailable
from app.core.llm_types import JsonRequest, LlmClient
from app.core.logging import get_logger
from app.core.text import NUL_CHARACTER
from app.ingestion.vocab import OTHER, VocabField, map_to_vocab
from app.search.prompts import PROMPT_VERSION, build_parse_messages
from app.search.schemas import (
    MAX_QUERY_CHARS,
    ParsedQuery,
    ParsedQueryWire,
    parsed_query_json_schema,
)

PARSER_TASK = "parse_query"
PARSER_TIMEOUT_S = 2.5
PARSER_MAX_TOKENS = 300
PARSER_ERRORS = (LlmTimeout, LlmOutputInvalid, LlmUnavailable, BudgetExceeded, TimeoutError)

logger = get_logger(__name__)


def build_request(settings: Settings, text: str) -> JsonRequest[ParsedQueryWire]:
    return JsonRequest(
        task=PARSER_TASK,
        prompt_version=PROMPT_VERSION,
        model=settings.live_model,
        reasoning=settings.parser_reasoning,
        messages=build_parse_messages(text),
        output_model=ParsedQueryWire,
        max_tokens=PARSER_MAX_TOKENS,
        timeout_s=PARSER_TIMEOUT_S,
        json_schema=parsed_query_json_schema(),
    )


def valid_bound(value: int | None) -> int | None:
    if value is None or value < 0 or value > MAX_INT4:
        return None
    return value


def ordered_bounds(low: int | None, high: int | None) -> tuple[int | None, int | None]:
    low, high = valid_bound(low), valid_bound(high)
    if low is not None and high is not None and low > high:
        return high, low
    return low, high


def sanitize_prices(wire: ParsedQueryWire) -> ParsedQueryWire:
    low, high = ordered_bounds(wire.price_min_cents, wire.price_max_cents)
    return wire.model_copy(update={"price_min_cents": low, "price_max_cents": high})


def clean_vocab(field: VocabField, value: str | None) -> str | None:
    mapped = map_to_vocab(field, value)
    return None if mapped == OTHER else mapped


def to_parsed_query(wire: ParsedQueryWire, text: str) -> ParsedQuery:
    clean = sanitize_prices(wire)
    stripped = clean.text.replace(NUL_CHARACTER, "").strip()[:MAX_QUERY_CHARS]
    return ParsedQuery(
        text=stripped if stripped else text,
        category=clean_vocab("category", clean.category),
        colour=clean_vocab("colour", clean.colour),
        material=clean_vocab("material", clean.material),
        style=clean_vocab("style", clean.style),
        shape=clean_vocab("shape", clean.shape),
        price_min_cents=clean.price_min_cents,
        price_max_cents=clean.price_max_cents,
        in_stock=True if clean.in_stock else None,
    )


async def parse_query(llm: LlmClient, settings: Settings, text: str) -> ParsedQuery | None:
    try:
        async with asyncio.timeout(PARSER_TIMEOUT_S):
            wire = await llm.complete_json(build_request(settings, text))
        return to_parsed_query(wire, text)
    except (*PARSER_ERRORS, ValidationError) as error:
        logger.warning("query parse failed: %s", type(error).__name__)
        return None
