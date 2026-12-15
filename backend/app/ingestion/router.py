from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import AfterValidator

from app.catalog.schemas import MAX_BRAND_CHARS, MAX_INT4, MAX_TITLE_CHARS
from app.catalog.service import ensure_demo_capacity
from app.catalog.service_view import upload_visibility
from app.core.auth import AuthUser, require_member
from app.core.budget import ensure_budget
from app.core.deps import AppDeps, get_deps
from app.core.ratelimit import rate_limit
from app.core.sse import sse_response
from app.core.text import reject_nul
from app.ingestion.images import MAX_UPLOAD_BYTES, validate_upload
from app.ingestion.schemas import IngestInput, UploadFields
from app.ingestion.service import ensure_new_image, ingest_events

router = APIRouter(prefix="/products", tags=["products"])


def read_fields(
    title: Annotated[
        str, Form(min_length=1, max_length=MAX_TITLE_CHARS), AfterValidator(reject_nul)
    ],
    price_cents: Annotated[int, Form(ge=0, le=MAX_INT4)],
    inventory_count: Annotated[int, Form(ge=0, le=MAX_INT4)],
    brand: Annotated[
        str | None, Form(max_length=MAX_BRAND_CHARS), AfterValidator(reject_nul)
    ] = None,
) -> UploadFields:
    return UploadFields(
        title=title, brand=brand or None, price_cents=price_cents, inventory_count=inventory_count
    )


@router.post("", response_model=None)
async def upload_product(
    deps: Annotated[AppDeps, Depends(get_deps)],
    user: Annotated[AuthUser, Depends(require_member)],
    _limit: Annotated[None, Depends(rate_limit("upload"))],
    fields: Annotated[UploadFields, Depends(read_fields)],
    image: Annotated[UploadFile, File()],
) -> StreamingResponse:
    await ensure_budget(deps)
    await ensure_demo_capacity(deps, user)
    content_type = image.content_type or ""
    data = await image.read(MAX_UPLOAD_BYTES + 1)
    validate_upload(data, content_type)
    await ensure_new_image(deps, data, user.id)
    ingest = IngestInput(
        image=data,
        content_type=content_type,
        source="upload",
        created_by=user.id,
        visibility=upload_visibility(user),
        **fields.model_dump(),
    )
    return sse_response(ingest_events(deps, ingest, "create"))
