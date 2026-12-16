from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.catalog.repo import MAX_PAGE_SIZE
from app.catalog.schemas import Product, ProductPage, ProductPatch
from app.catalog.service import delete_product, patch_events
from app.catalog.service_view import list_page, read_product
from app.core.auth import AuthUser, optional_user, require_member
from app.core.deps import AppDeps, get_deps
from app.core.ratelimit import rate_limit
from app.core.sse import sse_response

DEFAULT_PAGE_SIZE = 24
MAX_OFFSET = 10_000

router = APIRouter(prefix="/products", tags=["products"])

Deps = Annotated[AppDeps, Depends(get_deps)]
CurrentUser = Annotated[AuthUser, Depends(require_member)]
EditLimit = Annotated[None, Depends(rate_limit("edit"))]
Viewer = Annotated[AuthUser | None, Depends(optional_user)]


@router.get("")
async def list_catalogue(
    deps: Deps,
    viewer: Viewer,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
    mine: bool = False,
) -> ProductPage:
    return await list_page(deps, viewer, mine, limit, offset)


@router.get("/{product_id}")
async def get_one(product_id: UUID, deps: Deps, viewer: Viewer) -> Product:
    return await read_product(deps, product_id, viewer)


@router.patch("/{product_id}", response_model=None)
async def patch_product(
    product_id: UUID, patch: ProductPatch, deps: Deps, user: CurrentUser, _limit: EditLimit
) -> StreamingResponse:
    return sse_response(await patch_events(deps, user, product_id, patch))


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_product(
    product_id: UUID, deps: Deps, user: CurrentUser, _limit: EditLimit
) -> None:
    await delete_product(deps, user, product_id)
