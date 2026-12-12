from uuid import UUID

import asyncpg

from app.catalog.repo_insert import raise_if_value_check
from app.catalog.repo_read import NOT_FOUND_MESSAGE, Executor
from app.catalog.schemas import TextUpdate
from app.core.errors import NotFound

UPDATE_TEXT_SQL = """
update products
set title = coalesce($2, title),
    brand = coalesce($3, brand),
    details = coalesce($4, details),
    description = coalesce($5, description),
    embedding = $6,
    updated_at = now()
where id = $1
returning id
"""
UPDATE_PRICE_STOCK_SQL = """
update products
set price_cents = coalesce($2, price_cents),
    inventory_count = coalesce($3, inventory_count),
    updated_at = now()
where id = $1
returning id
"""
DELETE_PRODUCT_SQL = "delete from products where id = $1 returning image_key"
DELETE_BY_CREATOR_SQL = "delete from products where created_by = $1 returning image_key"


async def update_text(conn: Executor, id: UUID, u: TextUpdate) -> None:
    updated = await conn.fetchval(
        UPDATE_TEXT_SQL, id, u.title, u.brand, u.details, u.description, u.embedding
    )
    if updated is None:
        raise NotFound(NOT_FOUND_MESSAGE)


async def update_price_stock(
    conn: Executor, id: UUID, price_cents: int | None, inventory_count: int | None
) -> None:
    try:
        updated = await conn.fetchval(UPDATE_PRICE_STOCK_SQL, id, price_cents, inventory_count)
    except asyncpg.CheckViolationError as error:
        raise_if_value_check(error)
        raise
    if updated is None:
        raise NotFound(NOT_FOUND_MESSAGE)


async def delete_product(conn: Executor, id: UUID) -> str:
    key = await conn.fetchval(DELETE_PRODUCT_SQL, id)
    if key is None:
        raise NotFound(NOT_FOUND_MESSAGE)
    return key


async def delete_by_creator(conn: Executor, user_id: UUID) -> list[str]:
    keys: list[str] = []
    for record in await conn.fetch(DELETE_BY_CREATOR_SQL, user_id):
        keys.append(record["image_key"])
    return keys
