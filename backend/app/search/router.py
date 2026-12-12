import asyncio
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import TypeAdapter, ValidationError

from app.core.deps import AppDeps, get_deps
from app.core.errors import InvalidSearchRequest
from app.core.ratelimit import rate_limit
from app.ingestion.images import MAX_QUERY_PIXELS, MAX_UPLOAD_BYTES, validate_upload
from app.search.schemas import (
    FilterField,
    SearchConfig,
    SearchFilters,
    SearchRequest,
    SearchResponse,
)
from app.search.service import search

router = APIRouter(prefix="/search", tags=["search"])
CLEARED_FIELDS = TypeAdapter(list[FilterField])


@dataclass(frozen=True)
class SearchFields:
    text: str | None
    filters: str
    cleared: str
    config: SearchConfig
    session_id: str | None


def describe(error: ValidationError) -> str:
    problems: list[str] = []
    for problem in error.errors(include_url=False, include_context=False):
        parts: list[str] = []
        for part in problem["loc"]:
            parts.append(str(part))
        problems.append(f"{'.'.join(parts)}: {problem['msg']}")
    return "; ".join(problems)


def build_request(fields: SearchFields, data: bytes | None) -> SearchRequest:
    cleaned = (fields.text or "").strip() or None
    try:
        return SearchRequest(
            text=cleaned,
            image=data,
            filters=SearchFilters.model_validate_json(fields.filters),
            cleared=CLEARED_FIELDS.validate_json(fields.cleared),
            config=fields.config,
            session_id=fields.session_id or None,
        )
    except ValidationError as error:
        raise InvalidSearchRequest(describe(error)) from error


def read_fields(
    text: Annotated[str | None, Form()] = None,
    filters: Annotated[str, Form()] = "{}",
    config: Annotated[SearchConfig, Form()] = "hybrid_parser",
    session_id: Annotated[str | None, Form()] = None,
    cleared: Annotated[str, Form()] = "[]",
) -> SearchFields:
    return SearchFields(
        text=text, filters=filters, cleared=cleared, config=config, session_id=session_id
    )


@router.post("", dependencies=[Depends(rate_limit("search"))])
async def run_search(
    deps: Annotated[AppDeps, Depends(get_deps)],
    fields: Annotated[SearchFields, Depends(read_fields)],
    image: Annotated[UploadFile | None, File()] = None,
) -> SearchResponse:
    data: bytes | None = None
    if image is not None:
        data = await image.read(MAX_UPLOAD_BYTES + 1)
        await asyncio.to_thread(validate_upload, data, image.content_type or "", MAX_QUERY_PIXELS)
    return await search(deps, build_request(fields, data))
