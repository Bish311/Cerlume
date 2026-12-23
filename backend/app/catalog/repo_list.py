from dataclasses import dataclass
from uuid import UUID

from app.catalog.repo_read import (
    GET_PRODUCT_SQL,
    SELECT_PRODUCT_SQL,
    Executor,
    clamp_limit,
    to_product,
)
from app.catalog.schemas import Product, ProductPage
from app.core.auth import AuthUser

SCOPE_SQL = (
    "($1::bool or visibility = 'public') and ($2::uuid is null or created_by = $2)"
    " and ($3::text[] is null or category = any($3))"
)
LIST_SCOPED_SQL = (
    SELECT_PRODUCT_SQL + " where " + SCOPE_SQL + " order by created_at desc, id limit $4 offset $5"
)
COUNT_SCOPED_SQL = "select count(*) from products where " + SCOPE_SQL
GET_VISIBLE_SQL = GET_PRODUCT_SQL + " and (visibility = 'public' or created_by = $2 or $3::bool)"


@dataclass(frozen=True)
class Scope:
    include_private: bool
    owner: UUID | None
    viewer_id: UUID | None
    categories: tuple[str, ...] | None = None


async def list_scoped(conn: Executor, scope: Scope, limit: int, offset: int) -> ProductPage:
    total = await conn.fetchval(
        COUNT_SCOPED_SQL, scope.include_private, scope.owner, scope.categories
    )
    items: list[Product] = []
    for record in await conn.fetch(
        LIST_SCOPED_SQL,
        scope.include_private,
        scope.owner,
        scope.categories,
        clamp_limit(limit),
        max(offset, 0),
    ):
        items.append(to_product(record, scope.viewer_id))
    return ProductPage(items=items, total=total)


async def list_public(
    conn: Executor,
    limit: int,
    offset: int,
    viewer_id: UUID | None = None,
    categories: tuple[str, ...] | None = None,
) -> ProductPage:
    return await list_scoped(conn, Scope(False, None, viewer_id, categories), limit, offset)


async def list_owned(
    conn: Executor,
    owner: UUID,
    limit: int,
    offset: int,
    categories: tuple[str, ...] | None = None,
) -> ProductPage:
    return await list_scoped(conn, Scope(True, owner, owner, categories), limit, offset)


async def list_all(
    conn: Executor,
    limit: int,
    offset: int,
    viewer_id: UUID | None = None,
    categories: tuple[str, ...] | None = None,
) -> ProductPage:
    return await list_scoped(conn, Scope(True, None, viewer_id, categories), limit, offset)


async def get_visible(conn: Executor, id: UUID, viewer: AuthUser | None) -> Product | None:
    owner = viewer.id if viewer is not None else None
    is_admin = viewer is not None and viewer.role == "admin"
    record = await conn.fetchrow(GET_VISIBLE_SQL, id, owner, is_admin)
    return to_product(record, owner) if record is not None else None
