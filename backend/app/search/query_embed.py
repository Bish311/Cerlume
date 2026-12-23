import asyncio
from dataclasses import dataclass

from pydantic import ValidationError

from app.core.cache import CachedQuery, QueryCache, normalize_query, query_cache_key
from app.core.config import Settings
from app.core.deps import AppDeps
from app.core.errors import BudgetExceeded, LlmOutputInvalid, LlmTimeout, LlmUnavailable
from app.core.llm import EMBED_PROMPT_VERSION
from app.core.llm_types import LlmClient
from app.core.logging import get_logger
from app.ingestion.images import sha256_hex
from app.search.price_text import price_only_query
from app.search.prompts import PROMPT_VERSION
from app.search.query_parser import parse_query
from app.search.schemas import ParsedQuery, SearchRequest

EMBED_ERRORS = (BudgetExceeded, LlmUnavailable, LlmTimeout, LlmOutputInvalid)
PARSE_MODE = "parse"
NO_PARSE_MODE = "noparse"
KEY_JOINER = "|"
QUERY_EMBED_TIMEOUT_S = 4.0

logger = get_logger(__name__)


@dataclass(frozen=True)
class Resolved:
    parsed: ParsedQuery | None
    embedding: list[float] | None
    cache_hit: bool


def should_parse(req: SearchRequest) -> bool:
    return req.config == "hybrid_parser" and req.text is not None


def cache_key(settings: Settings, req: SearchRequest, preview: bytes | None) -> str:
    mode = PARSE_MODE if should_parse(req) else NO_PARSE_MODE
    model_ids = (
        settings.live_model,
        settings.parser_reasoning,
        settings.embed_model,
        str(settings.embed_dim),
        EMBED_PROMPT_VERSION,
        mode,
    )
    if preview is None:
        return query_cache_key("text", req.text or "", PROMPT_VERSION, model_ids)
    sha = sha256_hex(preview)
    subject = sha if req.text is None else sha + KEY_JOINER + normalize_query(req.text)
    return query_cache_key("image", subject, PROMPT_VERSION, model_ids)


async def load_cached(cache: QueryCache, key: str) -> Resolved | None:
    entry = await cache.get(key)
    if entry is None:
        return None
    try:
        parsed = None if entry.parsed is None else ParsedQuery.model_validate(entry.parsed)
    except ValidationError:
        return None
    return Resolved(parsed, entry.embedding, True)


async def timed_embed(llm: LlmClient, text: str, preview: bytes | None) -> list[float]:
    try:
        async with asyncio.timeout(QUERY_EMBED_TIMEOUT_S):
            return await llm.embed(text, preview)
    except TimeoutError as error:
        raise LlmTimeout("query embedding timed out") from error


async def embed_query(
    deps: AppDeps, req: SearchRequest, parsed: ParsedQuery | None, preview: bytes | None
) -> list[float] | None:
    text = parsed.text if parsed is not None else (req.text or "")
    try:
        return await timed_embed(deps.llm, text, preview)
    except EMBED_ERRORS as error:
        if req.text is None or req.config == "vector_only":
            raise
        logger.warning("query embedding failed, using keywords only: %s", type(error).__name__)
        return None


async def resolve_query(deps: AppDeps, req: SearchRequest, preview: bytes | None) -> Resolved:
    key = cache_key(deps.settings, req, preview)
    if req.use_cache:
        cached = await load_cached(deps.cache, key)
        if cached is not None:
            return cached
    parsed = None
    cacheable = True
    if should_parse(req) and req.text is not None:
        parsed = await parse_query(deps.llm, deps.settings, req.text)
        cacheable = parsed is not None
        if parsed is None:
            parsed = price_only_query(req.text)
    embedding = await embed_query(deps, req, parsed, preview)
    if embedding is not None and req.use_cache and cacheable:
        dumped = None if parsed is None else parsed.model_dump()
        await deps.cache.put(key, CachedQuery(parsed=dumped, embedding=embedding))
    return Resolved(parsed, embedding, False)
