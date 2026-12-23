from datetime import UTC, datetime, timedelta
from typing import Any, get_args
from uuid import UUID

import asyncpg
import pytest
from httpx import Response

from app.catalog.departments import DEPARTMENTS, DepartmentSlug, department_categories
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
HOME_PATH = "/api/departments"
SHELF_LIMIT = 12
OVERFULL = SHELF_LIMIT + 2
BASE_TIME = datetime(2026, 12, 1, tzinfo=UTC)
SET_CREATED_SQL = "update products set created_at = $2 where id = $1"
COUNT_LLM_CALLS_SQL = "select count(*) from llm_calls"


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


async def add_dated(
    pool: asyncpg.Pool, category: str, key: str, day: int, visibility: str = "public"
) -> str:
    product_id = await add_product(pool, category, key, visibility=visibility)
    await pool.execute(SET_CREATED_SQL, UUID(product_id), BASE_TIME + timedelta(days=day))
    return product_id


def shelves_by_slug(response: Response) -> dict[str, dict[str, Any]]:
    assert response.status_code == OK_STATUS
    shelves: dict[str, dict[str, Any]] = {}
    for shelf in response.json()["departments"]:
        shelves[shelf["slug"]] = shelf
    return shelves


def item_ids(shelf: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    for item in shelf["items"]:
        ids.append(item["id"])
    return ids


def test_departments_partition_the_category_vocabulary() -> None:
    listed: list[str] = []
    slugs: list[str] = []
    for department in DEPARTMENTS:
        slugs.append(department.slug)
        listed.extend(department.categories)
        assert department.cover in department.categories
        assert department_categories(department.slug) == department.categories
    assert sorted(listed) == sorted(set(CATEGORY) - {OTHER})
    assert list(get_args(DepartmentSlug)) == slugs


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


async def test_home_lists_departments_in_table_order_and_omits_empty_ones(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await add_product(pool, "toy", "a")
    await add_product(pool, "shoes", "b")
    await add_product(pool, "sofa", "c")
    await add_product(pool, OTHER, "d")
    await add_product(pool, "tent", "e", visibility="private")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    shelves = shelves_by_slug(response)
    assert list(shelves) == ["furniture", "shoes", "toys"]
    assert shelves["shoes"]["name"] == "Shoes"


async def test_home_is_empty_for_an_empty_catalogue(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    assert response.status_code == OK_STATUS
    assert response.json() == {"departments": []}


async def test_shelf_holds_the_newest_twelve_with_ties_broken_by_id(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    tied: list[str] = []
    for index in range(OVERFULL):
        tied.append(await add_dated(pool, "shoes", f"tied{index}", 1))
    newest = await add_dated(pool, "boots", "newest", 2)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    expected = [newest, *sorted(tied)[: SHELF_LIMIT - 1]]
    assert item_ids(shelves_by_slug(response)["shoes"]) == expected


async def test_shelf_takes_turns_between_categories(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    older = await add_dated(pool, "headphones", "older", 1)
    newer = await add_dated(pool, "headphones", "newer", 2)
    third = await add_dated(pool, "tripod", "third", 3)
    second = await add_dated(pool, "tripod", "second", 4)
    first = await add_dated(pool, "tripod", "first", 5)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    shelf = shelves_by_slug(response)["electronics"]
    assert item_ids(shelf) == [first, newer, second, older, third]


async def test_shelf_with_one_filled_category_holds_its_newest_twelve(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    added: list[str] = []
    for day in range(OVERFULL):
        added.append(await add_dated(pool, "shoes", f"day{day}", day))
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    expected = list(reversed(added))[:SHELF_LIMIT]
    assert item_ids(shelves_by_slug(response)["shoes"]) == expected


async def test_shelf_breaks_ties_inside_one_turn_by_id(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    sofas: list[str] = []
    benches: list[str] = []
    for index in range(ALL_SHOES):
        sofas.append(await add_dated(pool, "sofa", f"sofa{index}", 1))
        benches.append(await add_dated(pool, "bench", f"bench{index}", 1))
    expected: list[str] = []
    for turn in zip(sorted(sofas), sorted(benches), strict=True):
        expected.extend(sorted(turn))
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    assert item_ids(shelves_by_slug(response)["furniture"]) == expected


async def test_private_product_takes_no_turn_on_the_shelf(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    older = await add_dated(pool, "headphones", "older", 1)
    newer = await add_dated(pool, "headphones", "newer", 2)
    public = await add_dated(pool, "tripod", "public", 3)
    await add_dated(pool, "tripod", "private", 9, visibility="private")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH, headers=admin_headers())
    assert item_ids(shelves_by_slug(response)["electronics"]) == [public, newer, older]


async def test_cover_is_the_newest_cover_category_product_even_off_the_shelf(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await add_dated(pool, "sofa", "older", 1)
    tied = [await add_dated(pool, "sofa", "a", 2), await add_dated(pool, "sofa", "b", 2)]
    for category in department_categories("furniture")[1 : SHELF_LIMIT + 1]:
        await add_dated(pool, category, category, 3)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    shelf = shelves_by_slug(response)["furniture"]
    assert shelf["cover"]["id"] == min(tied)
    assert min(tied) not in item_ids(shelf)


async def test_cover_falls_back_to_the_first_item(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await add_dated(pool, "armchair", "older", 1)
    newest = await add_dated(pool, "bench", "newer", 2)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH)
    assert shelves_by_slug(response)["furniture"]["cover"]["id"] == newest


@pytest.mark.parametrize("headers", [{}, demo_headers(), admin_headers()])
async def test_home_hides_private_products_from_every_viewer(
    headers: dict[str, str], settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    public = await add_dated(pool, "sofa", "public", 1)
    await add_dated(pool, "sofa", "private", 2, visibility="private")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH, headers=headers)
    shelf = shelves_by_slug(response)["furniture"]
    assert shelf["cover"]["id"] == public
    assert item_ids(shelf) == [public]


@pytest.mark.parametrize(("headers", "owned"), [(demo_headers(), True), ({}, False)])
async def test_home_marks_the_viewers_own_products(
    headers: dict[str, str],
    owned: bool,
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
) -> None:
    await add_product(pool, "sofa", "a")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.get(HOME_PATH, headers=headers)
    shelf = shelves_by_slug(response)["furniture"]
    assert shelf["cover"]["is_mine"] is owned
    assert shelf["items"][0]["is_mine"] is owned


async def test_home_makes_no_model_call(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await add_product(pool, "shoes", "a")
    llm = FakeLlm()
    async with api_client(settings, pool, llm) as api:
        response = await api.client.get(HOME_PATH, headers=demo_headers())
    assert response.status_code == OK_STATUS
    assert llm.calls == []
    assert await pool.fetchval(COUNT_LLM_CALLS_SQL) == 0
