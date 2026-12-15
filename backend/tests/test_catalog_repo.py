import asyncio
from uuid import UUID, uuid4

import asyncpg
import pytest

from app.catalog.repo import (
    MAX_PAGE_SIZE,
    count_by_creator,
    delete_private,
    delete_product,
    find_id_by_sha,
    find_id_by_source,
    get_image_key,
    get_product,
    get_products_by_ids,
    get_visible,
    insert_product,
    list_all,
    list_image_keys,
    list_owned,
    list_public,
    update_price_stock,
    update_text,
)
from app.catalog.schemas import NewProduct, Product, TextUpdate
from app.core.auth import AuthUser
from app.core.errors import DuplicateImage, DuplicateSource, InvalidProductData, NotFound
from tests.db import insert_fixture_product

EMBEDDING_DIM = 1024
SHA_ONE = "a" * 64
SHA_TWO = "b" * 64
CREATOR_ONE = UUID("00000000-0000-4000-8000-000000000001")
CREATOR_TWO = UUID("00000000-0000-4000-8000-000000000002")
NEGATIVE = -1
NEW_PRICE_CENTS = 4500
NEW_STOCK = 9
OVERSIZED_COUNT = MAX_PAGE_SIZE + 5
PAGE_SIZE = 2
CREATOR_ONE_COUNT = 2
PRODUCT_TOTAL = 5


def embedding() -> list[float]:
    return [0.0] * (EMBEDDING_DIM - 1) + [1.0]


def ids_of(products: list[Product]) -> list[UUID]:
    ids: list[UUID] = []
    for product in products:
        ids.append(product.id)
    return ids


def new_product(**overrides: object) -> NewProduct:
    base = NewProduct(
        source="upload",
        title="Bish1 Walnut Side Table",
        brand="Bishwayan2 Works",
        price_cents=12900,
        inventory_count=3,
        image_key="bish1-table.webp",
        image_url="http://localhost:8000/images/bish1-table.webp",
        category="table",
        colour="brown",
        material="wood",
        style="mid-century",
        shape="rectangular",
        details="Four tapered legs",
        description="A small walnut side table",
        embedding=embedding(),
        created_by=CREATOR_ONE,
        visibility="public",
    )
    return base.model_copy(update=overrides)


async def test_insert_get_round_trip(pool: asyncpg.Pool) -> None:
    source = new_product(image_sha256=SHA_ONE)
    product_id = await insert_product(pool, source)
    fetched = await get_product(pool, product_id)
    assert fetched.id == product_id
    assert fetched.title == source.title
    assert fetched.brand == source.brand
    assert fetched.price_cents == source.price_cents
    assert fetched.inventory_count == source.inventory_count
    assert fetched.image_url == source.image_url
    assert fetched.category == "table"
    assert fetched.colour == "brown"
    assert fetched.material == "wood"
    assert fetched.style == "mid-century"
    assert fetched.shape == "rectangular"
    assert fetched.details == source.details
    assert fetched.description == source.description
    assert fetched.created_by == CREATOR_ONE
    assert fetched.source == "upload"
    assert fetched.created_at == fetched.updated_at


async def test_insert_binds_every_text_column_by_name(pool: asyncpg.Pool) -> None:
    source = new_product(
        brand="brand-value",
        category="category-value",
        colour="colour-value",
        material="material-value",
        style="style-value",
        shape="shape-value",
        details="details-value",
        description="description-value",
        source_id="source-id-value",
        image_key="image-key-value.webp",
        image_url="http://localhost:8000/images/image-url-value.webp",
        image_sha256=SHA_TWO,
    )
    product_id = await insert_product(pool, source)
    fetched = await get_product(pool, product_id)
    assert fetched.brand == "brand-value"
    assert fetched.category == "category-value"
    assert fetched.colour == "colour-value"
    assert fetched.material == "material-value"
    assert fetched.style == "style-value"
    assert fetched.shape == "shape-value"
    assert fetched.details == "details-value"
    assert fetched.description == "description-value"
    assert fetched.image_url == "http://localhost:8000/images/image-url-value.webp"
    assert await get_image_key(pool, product_id) == "image-key-value.webp"
    assert await find_id_by_sha(pool, SHA_TWO, CREATOR_ONE) == product_id
    assert await find_id_by_source(pool, "upload", "source-id-value") == product_id


async def test_get_missing_raises_not_found(pool: asyncpg.Pool) -> None:
    with pytest.raises(NotFound):
        await get_product(pool, uuid4())


async def test_get_products_by_ids_keeps_order_and_skips_missing(pool: asyncpg.Pool) -> None:
    first = await insert_product(pool, new_product(image_key="first.webp"))
    second = await insert_product(pool, new_product(image_key="second.webp"))
    found = await get_products_by_ids(pool, [second, uuid4(), first])
    assert ids_of(found) == [second, first]
    assert await get_products_by_ids(pool, []) == []


async def test_list_products_paginates_with_total(pool: asyncpg.Pool) -> None:
    created: list[UUID] = []
    for index in range(PRODUCT_TOTAL):
        created.append(await insert_product(pool, new_product(image_key=f"k{index}.webp")))
    first_page = await list_public(pool, PAGE_SIZE, 0)
    second_page = await list_public(pool, PAGE_SIZE, PAGE_SIZE)
    last_page = await list_public(pool, PAGE_SIZE, PAGE_SIZE * 2)
    assert first_page.total == PRODUCT_TOTAL
    assert len(first_page.items) == PAGE_SIZE
    assert len(second_page.items) == PAGE_SIZE
    assert len(last_page.items) == 1
    seen = ids_of(first_page.items) + ids_of(second_page.items) + ids_of(last_page.items)
    assert sorted(seen) == sorted(created)
    assert len(set(seen)) == PRODUCT_TOTAL


async def test_list_products_clamps_limit(pool: asyncpg.Pool) -> None:
    for index in range(OVERSIZED_COUNT):
        await insert_fixture_product(pool, image_key=f"bulk{index}.webp")
    page = await list_public(pool, OVERSIZED_COUNT, 0)
    assert page.total == OVERSIZED_COUNT
    assert len(page.items) == MAX_PAGE_SIZE


async def test_concurrent_same_sha_inserts_one_duplicate(pool: asyncpg.Pool) -> None:
    async with pool.acquire() as first_conn, pool.acquire() as second_conn:
        assert first_conn is not second_conn
        results = await asyncio.gather(
            insert_product(first_conn, new_product(image_sha256=SHA_ONE, image_key="one.webp")),
            insert_product(second_conn, new_product(image_sha256=SHA_ONE, image_key="two.webp")),
            return_exceptions=True,
        )
    winners: list[UUID] = []
    losers: list[BaseException] = []
    for result in results:
        if isinstance(result, UUID):
            winners.append(result)
        else:
            losers.append(result)
    assert len(winners) == 1
    assert len(losers) == 1
    assert isinstance(losers[0], DuplicateImage)
    assert await find_id_by_sha(pool, SHA_ONE, CREATOR_ONE) == winners[0]


async def test_same_sha_from_two_owners_is_allowed(pool: asyncpg.Pool) -> None:
    first = await insert_product(pool, new_product(image_sha256=SHA_ONE, image_key="one.webp"))
    second = await insert_product(
        pool, new_product(image_sha256=SHA_ONE, image_key="two.webp", created_by=CREATOR_TWO)
    )
    assert await find_id_by_sha(pool, SHA_ONE, CREATOR_ONE) == first
    assert await find_id_by_sha(pool, SHA_ONE, CREATOR_TWO) == second
    assert await find_id_by_sha(pool, SHA_ONE, None) is None


async def test_ownerless_same_sha_is_still_a_duplicate(pool: asyncpg.Pool) -> None:
    await insert_product(
        pool, new_product(image_sha256=SHA_ONE, image_key="one.webp", created_by=None)
    )
    with pytest.raises(DuplicateImage):
        await insert_product(
            pool, new_product(image_sha256=SHA_ONE, image_key="two.webp", created_by=None)
        )
    assert await find_id_by_sha(pool, SHA_ONE, None) is not None


async def test_duplicate_source_pair_raises_duplicate_source(pool: asyncpg.Pool) -> None:
    await insert_product(pool, new_product(source="abo", source_id="B0001"))
    with pytest.raises(DuplicateSource):
        await insert_product(pool, new_product(source="abo", source_id="B0001"))


async def test_negative_price_insert_raises_invalid_data(pool: asyncpg.Pool) -> None:
    with pytest.raises(InvalidProductData):
        await insert_product(pool, new_product(price_cents=NEGATIVE))


async def test_insert_other_check_violation_is_not_remapped(pool: asyncpg.Pool) -> None:
    with pytest.raises(asyncpg.CheckViolationError):
        await insert_product(pool, new_product(source="bogus"))


async def test_list_products_clamps_negative_limit_and_offset(pool: asyncpg.Pool) -> None:
    await insert_product(pool, new_product(image_key="one.webp"))
    await insert_product(pool, new_product(image_key="two.webp"))
    empty = await list_public(pool, NEGATIVE, 0)
    assert empty.items == []
    assert empty.total == PAGE_SIZE
    shifted = await list_public(pool, PAGE_SIZE, NEGATIVE)
    assert len(shifted.items) == PAGE_SIZE


async def test_find_by_sha_and_source(pool: asyncpg.Pool) -> None:
    product_id = await insert_product(
        pool, new_product(source="abo", source_id="B0002", image_sha256=SHA_TWO)
    )
    assert await find_id_by_sha(pool, SHA_TWO, CREATOR_ONE) == product_id
    assert await find_id_by_sha(pool, SHA_ONE, CREATOR_ONE) is None
    assert await find_id_by_source(pool, "abo", "B0002") == product_id
    assert await find_id_by_source(pool, "abo", "B9999") is None


async def test_update_text_changes_fields_and_advances_updated_at(pool: asyncpg.Pool) -> None:
    product_id = await insert_product(pool, new_product())
    before = await get_product(pool, product_id)
    update = TextUpdate(
        title="Bish1 Oak Bench",
        brand=None,
        details="Slatted seat",
        description="An oak bench",
        embedding=embedding(),
    )
    await update_text(pool, product_id, update)
    after = await get_product(pool, product_id)
    assert after.title == "Bish1 Oak Bench"
    assert after.brand == before.brand
    assert after.details == "Slatted seat"
    assert after.description == "An oak bench"
    assert after.price_cents == before.price_cents
    assert after.updated_at > before.updated_at
    assert after.created_at == before.created_at


async def test_update_text_leaves_fields_that_were_not_given(pool: asyncpg.Pool) -> None:
    product_id = await insert_product(pool, new_product())
    before = await get_product(pool, product_id)
    update = TextUpdate(
        title="Bish1 Oak Bench",
        brand=None,
        details=None,
        description=None,
        embedding=embedding(),
    )
    await update_text(pool, product_id, update)
    after = await get_product(pool, product_id)
    assert after.title == "Bish1 Oak Bench"
    assert (after.brand, after.details, after.description) == (
        before.brand,
        before.details,
        before.description,
    )


async def test_update_text_missing_raises_not_found(pool: asyncpg.Pool) -> None:
    update = TextUpdate(title="t", brand=None, details="d", description="x", embedding=embedding())
    with pytest.raises(NotFound):
        await update_text(pool, uuid4(), update)


async def test_update_price_stock_none_leaves_column(pool: asyncpg.Pool) -> None:
    product_id = await insert_product(pool, new_product())
    before = await get_product(pool, product_id)
    await update_price_stock(pool, product_id, NEW_PRICE_CENTS, None)
    priced = await get_product(pool, product_id)
    assert priced.price_cents == NEW_PRICE_CENTS
    assert priced.inventory_count == before.inventory_count
    assert priced.updated_at > before.updated_at
    await update_price_stock(pool, product_id, None, NEW_STOCK)
    stocked = await get_product(pool, product_id)
    assert stocked.price_cents == NEW_PRICE_CENTS
    assert stocked.inventory_count == NEW_STOCK
    assert stocked.updated_at > priced.updated_at


async def test_update_price_stock_negative_raises_invalid_data(pool: asyncpg.Pool) -> None:
    product_id = await insert_product(pool, new_product())
    with pytest.raises(InvalidProductData):
        await update_price_stock(pool, product_id, NEGATIVE, None)
    with pytest.raises(InvalidProductData):
        await update_price_stock(pool, product_id, None, NEGATIVE)


async def test_update_price_stock_missing_raises_not_found(pool: asyncpg.Pool) -> None:
    with pytest.raises(NotFound):
        await update_price_stock(pool, uuid4(), NEW_PRICE_CENTS, None)


async def test_delete_returns_key_then_get_raises(pool: asyncpg.Pool) -> None:
    product_id = await insert_product(pool, new_product(image_key="gone.webp"))
    assert await delete_product(pool, product_id) == "gone.webp"
    with pytest.raises(NotFound):
        await get_product(pool, product_id)
    with pytest.raises(NotFound):
        await delete_product(pool, product_id)


async def test_get_image_key_and_list_image_keys(pool: asyncpg.Pool) -> None:
    first = await insert_product(pool, new_product(image_key="first.webp"))
    await insert_product(pool, new_product(image_key="second.webp"))
    assert await get_image_key(pool, first) == "first.webp"
    assert await list_image_keys(pool) == {"first.webp", "second.webp"}
    with pytest.raises(NotFound):
        await get_image_key(pool, uuid4())


async def test_creator_count_only_counts_that_creator(pool: asyncpg.Pool) -> None:
    await insert_product(pool, new_product(image_key="a1.webp", created_by=CREATOR_ONE))
    await insert_product(pool, new_product(image_key="a2.webp", created_by=CREATOR_ONE))
    await insert_product(pool, new_product(image_key="b1.webp", created_by=CREATOR_TWO))
    assert await count_by_creator(pool, CREATOR_ONE) == CREATOR_ONE_COUNT
    assert await count_by_creator(pool, CREATOR_TWO) == 1


async def seed_visibility(pool: asyncpg.Pool) -> dict[str, UUID]:
    ids: dict[str, UUID] = {}
    ids["public"] = await insert_product(pool, new_product(image_key="pub.webp"))
    ids["mine"] = await insert_product(
        pool, new_product(image_key="mine.webp", created_by=CREATOR_ONE, visibility="private")
    )
    ids["theirs"] = await insert_product(
        pool, new_product(image_key="theirs.webp", created_by=CREATOR_TWO, visibility="private")
    )
    return ids


async def test_list_scopes(pool: asyncpg.Pool) -> None:
    ids = await seed_visibility(pool)
    public = await list_public(pool, MAX_PAGE_SIZE, 0)
    owned = await list_owned(pool, CREATOR_ONE, MAX_PAGE_SIZE, 0)
    everything = await list_all(pool, MAX_PAGE_SIZE, 0)
    assert ids_of(public.items) == [ids["public"]]
    assert public.total == 1
    assert sorted(ids_of(owned.items)) == sorted([ids["public"], ids["mine"]])
    assert owned.total == len(owned.items)
    assert sorted(ids_of(everything.items)) == sorted(ids.values())
    assert everything.total == len(ids)


async def test_get_visible_hides_private_from_everyone_but_owner_and_admin(
    pool: asyncpg.Pool,
) -> None:
    ids = await seed_visibility(pool)
    owner = AuthUser(id=CREATOR_ONE, role="demo")
    stranger = AuthUser(id=CREATOR_TWO, role="demo")
    admin = AuthUser(id=uuid4(), role="admin")
    assert (await get_visible(pool, ids["public"], None)) is not None
    assert await get_visible(pool, ids["mine"], None) is None
    assert await get_visible(pool, ids["mine"], stranger) is None
    assert await get_visible(pool, ids["mine"], owner) is not None
    assert await get_visible(pool, ids["mine"], admin) is not None
    assert await get_visible(pool, uuid4(), admin) is None


async def test_search_lookup_skips_private(pool: asyncpg.Pool) -> None:
    ids = await seed_visibility(pool)
    found = await get_products_by_ids(pool, list(ids.values()))
    assert ids_of(found) == [ids["public"]]


async def test_delete_private_removes_only_private_rows(pool: asyncpg.Pool) -> None:
    ids = await seed_visibility(pool)
    keys = await delete_private(pool)
    assert sorted(keys) == ["mine.webp", "theirs.webp"]
    assert ids_of((await list_all(pool, PAGE_SIZE, 0)).items) == [ids["public"]]
