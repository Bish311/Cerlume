from uuid import UUID

import asyncpg

from app.catalog.repo_read import NOT_FOUND_MESSAGE, Executor
from app.catalog.schemas import NewProduct, TextUpdate
from app.core.errors import DuplicateImage, DuplicateSource, InvalidProductData, NotFound

SHA_CONSTRAINT = "products_image_sha256_unique"
SOURCE_CONSTRAINT = "products_source_source_id_unique"
INSERT_PRODUCT_SQL = """
insert into products
  (source, source_id, title, brand, price_cents, inventory_count, image_key, image_url,
   image_sha256, category, colour, material, style, shape, details, description,
   embedding, created_by)
values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18)
returning id
"""
UPDATE_TEXT_SQL = """
update products
set title = $2, brand = $3, details = $4, description = $5, embedding = $6, updated_at = now()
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
DUPLICATE_SOURCE_MESSAGE = "product source already exists"
DUPLICATE_IMAGE_MESSAGE = "image already exists"
INVALID_DATA_MESSAGE = "price and stock must not be negative"


async def insert_product(conn: Executor, p: NewProduct) -> UUID:
    try:
        return await conn.fetchval(INSERT_PRODUCT_SQL, *p.model_dump().values())
    except asyncpg.UniqueViolationError as error:
        if error.constraint_name == SHA_CONSTRAINT:
            raise DuplicateImage(DUPLICATE_IMAGE_MESSAGE) from error
        if error.constraint_name == SOURCE_CONSTRAINT:
            raise DuplicateSource(DUPLICATE_SOURCE_MESSAGE) from error
        raise
    except asyncpg.CheckViolationError as error:
        raise InvalidProductData(INVALID_DATA_MESSAGE) from error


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
        raise InvalidProductData(INVALID_DATA_MESSAGE) from error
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
