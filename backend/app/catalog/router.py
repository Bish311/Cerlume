from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.catalog.repo import MAX_PAGE_SIZE, get_product, list_products
from app.catalog.schemas import Product, ProductPage, ProductPatch
from app.catalog.service import delete_product, patch_events
from app.core.auth import AuthUser, require_user
from app.core.deps import AppDeps, get_deps
from app.core.sse import sse_response

DEFAULT_PAGE_SIZE = 24

router = APIRouter(prefix="/products", tags=["products"])

Deps = Annotated[AppDeps, Depends(get_deps)]
CurrentUser = Annotated[AuthUser, Depends(require_user)]


@router.get("")
async def list_page(
    deps: Deps,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ProductPage:
    return await list_products(deps.pool, limit, offset)


@router.get("/{product_id}")
async def read_product(product_id: UUID, deps: Deps) -> Product:
    return await get_product(deps.pool, product_id)


@router.patch("/{product_id}", response_model=None)
async def patch_product(
    product_id: UUID, patch: ProductPatch, deps: Deps, user: CurrentUser
) -> StreamingResponse:
    return sse_response(await patch_events(deps, user, product_id, patch))


@router.delete("/{product_id}", status_code=204)
async def remove_product(product_id: UUID, deps: Deps, user: CurrentUser) -> None:
    await delete_product(deps, user, product_id)
