from uuid import UUID

from app.catalog.repo import get_visible, list_all, list_owned, list_public
from app.catalog.schemas import Product, ProductPage, Visibility
from app.core.auth import AuthUser
from app.core.deps import AppDeps
from app.core.errors import NotFound, Unauthorized

NOT_FOUND_MESSAGE = "product not found"
MINE_NEEDS_TOKEN = "sign in to list your products"


def upload_visibility(user: AuthUser) -> Visibility:
    return "private" if user.role == "demo" else "public"


async def list_page(
    deps: AppDeps, viewer: AuthUser | None, mine: bool, limit: int, offset: int
) -> ProductPage:
    if not mine:
        return await list_public(deps.pool, limit, offset)
    if viewer is None:
        raise Unauthorized(MINE_NEEDS_TOKEN)
    if viewer.role == "admin":
        return await list_all(deps.pool, limit, offset)
    return await list_owned(deps.pool, viewer.id, limit, offset)


async def read_product(deps: AppDeps, id: UUID, viewer: AuthUser | None) -> Product:
    product = await get_visible(deps.pool, id, viewer)
    if product is None:
        raise NotFound(NOT_FOUND_MESSAGE)
    return product
