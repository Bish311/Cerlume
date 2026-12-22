from uuid import UUID

from app.catalog.departments import DEPARTMENTS, department_categories
from app.catalog.repo import (
    get_visible,
    list_all,
    list_covers,
    list_owned,
    list_public,
    list_shelf_items,
)
from app.catalog.repo_read import NOT_FOUND_MESSAGE
from app.catalog.schemas import (
    DepartmentList,
    DepartmentShelf,
    Product,
    ProductListQuery,
    ProductPage,
    Visibility,
)
from app.core.auth import AuthUser, ensure_member
from app.core.deps import AppDeps
from app.core.errors import NotFound, Unauthorized

MINE_NEEDS_TOKEN = "sign in to list your products"
SHELF_SIZE = 12


def upload_visibility(user: AuthUser) -> Visibility:
    return "public" if user.role == "admin" else "private"


async def list_page(deps: AppDeps, viewer: AuthUser | None, query: ProductListQuery) -> ProductPage:
    department = query.department
    categories = department_categories(department) if department is not None else None
    limit, offset = query.limit, query.offset
    viewer_id = viewer.id if viewer is not None else None
    if not query.mine:
        return await list_public(deps.pool, limit, offset, viewer_id, categories)
    if viewer is None:
        raise Unauthorized(MINE_NEEDS_TOKEN)
    ensure_member(viewer)
    if viewer.role == "admin":
        return await list_all(deps.pool, limit, offset, viewer.id, categories)
    return await list_owned(deps.pool, viewer.id, limit, offset, categories)


async def read_departments(deps: AppDeps, viewer: AuthUser | None) -> DepartmentList:
    viewer_id = viewer.id if viewer is not None else None
    shelves = await list_shelf_items(deps.pool, SHELF_SIZE, viewer_id)
    covers = await list_covers(deps.pool, viewer_id)
    departments: list[DepartmentShelf] = []
    for department in DEPARTMENTS:
        items = shelves.get(department.slug)
        if items is None:
            continue
        cover = covers.get(department.cover, items[0])
        shelf = DepartmentShelf(
            slug=department.slug, name=department.name, cover=cover, items=items
        )
        departments.append(shelf)
    return DepartmentList(departments=departments)


async def read_product(deps: AppDeps, id: UUID, viewer: AuthUser | None) -> Product:
    product = await get_visible(deps.pool, id, viewer)
    if product is None:
        raise NotFound(NOT_FOUND_MESSAGE)
    return product
