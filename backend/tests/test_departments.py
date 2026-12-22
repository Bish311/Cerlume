from uuid import UUID

import asyncpg
import pytest
from httpx import Response

from app.catalog.departments import DEPARTMENTS, department_categories
from app.core.config import Settings
from app.ingestion.vocab import CATEGORY, OTHER
from tests.api_support import (
    ADMIN_ID,
    DEMO_ID,
    OTHER_DEMO_ID,
    admin_headers,
    api_client,
    demo_headers,
)
from tests.db import RedisClient, insert_fixture_product
from tests.fakes import FakeLlm

OK_STATUS = 200
UNPROCESSABLE = 422
PAGE_SIZE = 2
SHOE_AND_BOOT = 2
ALL_SHOES = 3
SHOES_PATH = "/api/products?department=shoes"


async def add_product(
    pool: asyncpg.Pool,
    category: str,
    key: str,
    created_by: UUID = DEMO_ID,
    visibility: str = "public",
) -> str:
    product_id = await insert_fixture_product(
        pool,
        category=category,
        image_key=f"{key}.webp",
        created_by=created_by,
        visibility=visibility,
    )
    return str(product_id)


def listed_ids(response: Response) -> set[str]:
    assert response.status_code == OK_STATUS
    ids: set[str] = set()
    for item in response.json()["items"]:
        ids.add(item["id"])
    return ids


def test_departments_partition_the_category_vocabulary() -> None:
    listed: list[str] = []
    for department in DEPARTMENTS:
        listed.extend(department.categories)
        assert department.cover in department.categories
        assert department_categories(department.slug) == department.categories
    assert sorted(listed) == sorted(set(CATEGORY) - {OTHER})


async def test_department_lists_only_its_categories(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    shoe = await add_product(pool, "shoes", "a")
    boot = await add_product(pool, "boots", "b")
    await add_product(pool, "sofa", "c")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(SHOES_PATH)
    assert listed_ids(response) == {shoe, boot}
    assert response.json()["total"] == SHOE_AND_BOOT


async def test_department_pages_inside_the_department(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    oldest = await add_product(pool, "shoes", "a")
    middle = await add_product(pool, "boots", "b")
    await add_product(pool, "sofa", "c")
    newest = await add_product(pool, "sandals", "d")
    async with api_client(settings, pool, FakeLlm()) as api:
        first = await api.client.get(f"{SHOES_PATH}&limit={PAGE_SIZE}")
        second = await api.client.get(f"{SHOES_PATH}&limit={PAGE_SIZE}&offset={PAGE_SIZE}")
    assert listed_ids(first) == {newest, middle}
    assert listed_ids(second) == {oldest}
    assert first.json()["total"] == ALL_SHOES
    assert second.json()["total"] == ALL_SHOES


@pytest.mark.parametrize("headers", [{}, demo_headers(), admin_headers()])
async def test_department_hides_private_products_from_every_viewer(
    headers: dict[str, str], settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await add_product(pool, "shoes", "a", visibility="private")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(SHOES_PATH, headers=headers)
    assert listed_ids(response) == set()
    assert response.json()["total"] == 0


async def test_unknown_department_is_rejected(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get("/api/products?department=unknown")
    assert response.status_code == UNPROCESSABLE


async def test_mine_with_department_filters_for_creator_and_admin(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    own = await add_product(pool, "shoes", "a", visibility="private")
    other = await add_product(pool, "boots", "b", created_by=OTHER_DEMO_ID, visibility="private")
    catalogue = await add_product(pool, "shoes", "c", created_by=ADMIN_ID)
    await add_product(pool, "sofa", "d")
    await add_product(pool, "sofa", "e", created_by=ADMIN_ID)
    async with api_client(settings, pool, FakeLlm()) as api:
        creator = await api.client.get(f"{SHOES_PATH}&mine=true", headers=demo_headers())
        admin = await api.client.get(f"{SHOES_PATH}&mine=true", headers=admin_headers())
    assert listed_ids(creator) == {own}
    assert creator.json()["total"] == 1
    assert listed_ids(admin) == {own, other, catalogue}
    assert admin.json()["total"] == ALL_SHOES
