from typing import Any
from uuid import UUID

import asyncpg
from asyncpg.pool import PoolConnectionProxy

from app.catalog.schemas import Product, ProductPage
from app.core.errors import NotFound

MAX_PAGE_SIZE = 100
PRODUCT_COLUMNS = (
    "id",
    "source",
    "title",
    "brand",
    "price_cents",
    "inventory_count",
    "image_url",
    "category",
    "colour",
    "material",
    "style",
    "shape",
    "details",
    "description",
    "created_by",
    "created_at",
    "updated_at",
)
SELECT_PRODUCT_SQL = "select " + ", ".join(PRODUCT_COLUMNS) + " from products"
GET_PRODUCT_SQL = SELECT_PRODUCT_SQL + " where id = $1"
GET_BY_IDS_SQL = SELECT_PRODUCT_SQL + " where id = any($1::uuid[])"
LIST_PRODUCTS_SQL = SELECT_PRODUCT_SQL + " order by created_at desc, id limit $1 offset $2"
COUNT_PRODUCTS_SQL = "select count(*) from products"
FIND_BY_SHA_SQL = "select id from products where image_sha256 = $1"
FIND_BY_SOURCE_SQL = "select id from products where source = $1 and source_id = $2"
COUNT_BY_CREATOR_SQL = "select count(*) from products where created_by = $1"
GET_IMAGE_KEY_SQL = "select image_key from products where id = $1"
LIST_IMAGE_KEYS_SQL = "select image_key from products"
NOT_FOUND_MESSAGE = "product not found"

Executor = asyncpg.Pool | asyncpg.Connection | PoolConnectionProxy


def to_product(record: asyncpg.Record) -> Product:
    values: dict[str, Any] = {}
    for column in PRODUCT_COLUMNS:
        values[column] = record[column]
    return Product.model_validate(values)


def clamp_limit(limit: int) -> int:
    return max(0, min(limit, MAX_PAGE_SIZE))


async def get_product(conn: Executor, id: UUID) -> Product:
    record = await conn.fetchrow(GET_PRODUCT_SQL, id)
    if record is None:
        raise NotFound(NOT_FOUND_MESSAGE)
    return to_product(record)


async def get_products_by_ids(conn: Executor, ids: list[UUID]) -> list[Product]:
    by_id: dict[UUID, Product] = {}
    for record in await conn.fetch(GET_BY_IDS_SQL, ids):
        by_id[record["id"]] = to_product(record)
    ordered: list[Product] = []
    for id in ids:
        if id in by_id:
            ordered.append(by_id[id])
    return ordered


async def list_products(conn: Executor, limit: int, offset: int) -> ProductPage:
    total = await conn.fetchval(COUNT_PRODUCTS_SQL)
    items: list[Product] = []
    for record in await conn.fetch(LIST_PRODUCTS_SQL, clamp_limit(limit), max(offset, 0)):
        items.append(to_product(record))
    return ProductPage(items=items, total=total)


async def find_id_by_sha(conn: Executor, sha: str) -> UUID | None:
    return await conn.fetchval(FIND_BY_SHA_SQL, sha)


async def find_id_by_source(conn: Executor, source: str, source_id: str) -> UUID | None:
    return await conn.fetchval(FIND_BY_SOURCE_SQL, source, source_id)


async def count_by_creator(conn: Executor, user_id: UUID) -> int:
    return await conn.fetchval(COUNT_BY_CREATOR_SQL, user_id)


async def get_image_key(conn: Executor, id: UUID) -> str:
    key = await conn.fetchval(GET_IMAGE_KEY_SQL, id)
    if key is None:
        raise NotFound(NOT_FOUND_MESSAGE)
    return key


async def list_image_keys(conn: Executor) -> set[str]:
    keys: set[str] = set()
    for record in await conn.fetch(LIST_IMAGE_KEYS_SQL):
        keys.add(record["image_key"])
    return keys
