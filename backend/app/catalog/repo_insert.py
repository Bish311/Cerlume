from uuid import UUID

import asyncpg

from app.catalog.repo_read import Executor
from app.catalog.schemas import NewProduct
from app.core.errors import DuplicateImage, DuplicateSource, InvalidProductData

SHA_CONSTRAINT = "products_owner_image_sha256_unique"
SOURCE_CONSTRAINT = "products_source_source_id_unique"
VALUE_CHECK_CONSTRAINTS = ("products_price_cents_check", "products_inventory_count_check")
INSERT_COLUMNS = (
    "source",
    "source_id",
    "title",
    "brand",
    "price_cents",
    "inventory_count",
    "image_key",
    "image_url",
    "image_sha256",
    "category",
    "colour",
    "material",
    "style",
    "shape",
    "details",
    "description",
    "embedding",
    "created_by",
    "visibility",
)


def build_insert_sql() -> str:
    placeholders: list[str] = []
    for index in range(len(INSERT_COLUMNS)):
        placeholders.append("$" + str(index + 1))
    columns = ", ".join(INSERT_COLUMNS)
    return (
        "insert into products ("
        + columns
        + ") values ("
        + ", ".join(placeholders)
        + ") returning id"
    )


INSERT_PRODUCT_SQL = build_insert_sql()
DUPLICATE_SOURCE_MESSAGE = "product source already exists"
DUPLICATE_IMAGE_MESSAGE = "image already exists"
INVALID_DATA_MESSAGE = "price and stock must not be negative"


def insert_arguments(p: NewProduct) -> list[object]:
    arguments: list[object] = []
    for column in INSERT_COLUMNS:
        arguments.append(getattr(p, column))
    return arguments


def raise_if_value_check(error: asyncpg.CheckViolationError) -> None:
    if error.constraint_name in VALUE_CHECK_CONSTRAINTS:
        raise InvalidProductData(INVALID_DATA_MESSAGE) from error


async def insert_product(conn: Executor, p: NewProduct) -> UUID:
    try:
        return await conn.fetchval(INSERT_PRODUCT_SQL, *insert_arguments(p))
    except asyncpg.UniqueViolationError as error:
        if error.constraint_name == SHA_CONSTRAINT:
            raise DuplicateImage(DUPLICATE_IMAGE_MESSAGE) from error
        if error.constraint_name == SOURCE_CONSTRAINT:
            raise DuplicateSource(DUPLICATE_SOURCE_MESSAGE) from error
        raise
    except asyncpg.CheckViolationError as error:
        raise_if_value_check(error)
        raise
