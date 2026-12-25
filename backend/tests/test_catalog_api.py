import io
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import pytest
from PIL import Image

from app.catalog.repo import get_product
from app.catalog.schemas import MAX_INT4, ProductPatch
from app.catalog.service import DEMO_PRODUCT_CAP, patch_events
from app.catalog.service_view import upload_visibility
from app.core.auth import AuthUser
from app.core.clock import utc_today
from app.core.config import Settings
from app.core.errors import LlmTimeout, NotFound, StorageFailure
from app.ingestion.images import MAX_UPLOAD_BYTES
from app.ingestion.schemas import Enrichment, StepName
from tests.api_support import (
    ADMIN_ID,
    DEMO_ID,
    OTHER_DEMO_ID,
    UPLOAD_PATH,
    WAITLISTED_ID,
    Api,
    admin_headers,
    api_client,
    demo_headers,
    event_names,
    other_demo_headers,
    parse_sse,
    post_upload,
    upload_form,
    waitlisted_headers,
)
from tests.db import RedisClient, insert_fixture_product, seed_budget_day
from tests.fakes import FakeLlm
from tests.ingest_support import (
    EDIT_SKIPPED,
    STEP_ORDER,
    EmbedDownLlm,
    enrich_script,
    enrichment,
    make_image,
)
from tests.storage_support import all_keys

OK_STATUS = 200
TWO_PRODUCTS = 2
FOUR_PRODUCTS = 4
NO_CONTENT = 204
UNAUTHORIZED = 401
FORBIDDEN = 403
NOT_FOUND = 404
CONFLICT = 409
INTERNAL = 500
UNSUPPORTED = 415
TOO_LARGE = 413
OVERLONG_TITLE = "x" * 250
UNPROCESSABLE = 422
TOO_MANY = 429
UPLOAD_LIMIT = 5
EDIT_LIMIT = 20
CLIENT_IP = "127.0.0.1"
UNAVAILABLE = 503
TINY_BUDGET = 100
STORED_KEY = "catalog/bish1-table.webp"
NEW_PRICE = 4500
NEW_STOCK = 9
NEW_TITLE = "Bishwayan2 Oak Side Table"
NEW_BRAND = "Bish1 Joinery"
NEW_DETAILS = "Two drawers"
TOO_LONG_TITLE = "x" * 201
OVER_PAGE_SIZE = 101
OVER_OFFSET = 10_001
MAX_OFFSET_OK = 10_000
FLOOD_SIZE = (13000, 13000)


def encode_flat_png(size: tuple[int, int]) -> bytes:
    buffer = io.BytesIO()
    Image.new("1", size).save(buffer, format="PNG")
    return buffer.getvalue()


def ids_in(page: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    for item in page["items"]:
        ids.append(item["id"])
    return ids


def mine_flags(page: dict[str, Any]) -> list[bool]:
    flags: list[bool] = []
    for item in page["items"]:
        flags.append(item["is_mine"])
    return sorted(flags)


def colour_image(index: int) -> bytes:
    return make_image((index * 30, 10, 10))


async def seed_stored(
    api: Api, created_by: UUID | None, pool: asyncpg.Pool, **overrides: object
) -> UUID:
    await api.deps.storage.put(STORED_KEY, make_image((9, 9, 9)), "image/webp")
    return await insert_fixture_product(
        pool, created_by=created_by, image_key=STORED_KEY, **overrides
    )


async def test_demo_upload_streams_steps_then_done(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        response = await post_upload(api, colour_image(1), demo_headers())
    frames = parse_sse(response.text)
    assert response.status_code == OK_STATUS
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    assert frames[-1].event == "done"
    pairs: list[tuple[StepName, str]] = []
    for frame in frames[:-1]:
        assert frame.event == "step"
        pairs.append((frame.data["step"], frame.data["status"]))
    expected: list[tuple[StepName, str]] = []
    for step in STEP_ORDER:
        expected.append((step, "running"))
        expected.append((step, "done"))
    assert pairs == expected
    product = await get_product(pool, UUID(frames[-1].data["product_id"]))
    assert product.created_by == DEMO_ID
    assert product.source == "upload"


async def test_demo_upload_is_private(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        response = await post_upload(api, colour_image(1), demo_headers())
        product_id = parse_sse(response.text)[-1].data["product_id"]
        anonymous = await api.client.get("/api/products")
        mine = await api.client.get(
            "/api/products", params={"mine": "true"}, headers=demo_headers()
        )
    assert (await get_product(pool, UUID(product_id))).visibility == "private"
    assert anonymous.json() == {"items": [], "total": 0}
    assert ids_in(mine.json()) == [product_id]
    assert mine.json()["items"][0]["visibility"] == "private"


async def test_admin_upload_is_public(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        response = await post_upload(api, colour_image(1), admin_headers())
        anonymous = await api.client.get("/api/products")
    product_id = parse_sse(response.text)[-1].data["product_id"]
    assert ids_in(anonymous.json()) == [product_id]


async def test_private_product_404_for_stranger(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID, visibility="private")
    path = f"/api/products/{product_id}"
    async with api_client(settings, pool, FakeLlm()) as api:
        anonymous = await api.client.get(path)
        stranger = await api.client.get(path, headers=other_demo_headers())
        owner = await api.client.get(path, headers=demo_headers())
        admin = await api.client.get(path, headers=admin_headers())
        missing = await api.client.get(f"/api/products/{uuid4()}", headers=other_demo_headers())
    assert anonymous.status_code == NOT_FOUND
    assert stranger.status_code == NOT_FOUND
    assert stranger.json()["error"] == anonymous.json()["error"] == missing.json()["error"]
    assert stranger.json()["message"] == missing.json()["message"]
    assert owner.status_code == OK_STATUS
    assert admin.status_code == OK_STATUS


async def test_waitlisted_cannot_upload(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        response = await post_upload(api, colour_image(1), waitlisted_headers())
    assert response.status_code == FORBIDDEN
    assert response.json()["error"] == "waitlisted"
    assert llm.calls == []
    assert await pool.fetchval("select count(*) from products") == 0


async def test_waitlisted_cannot_edit_delete_list_mine_or_read_analytics(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=WAITLISTED_ID)
    path = f"/api/products/{product_id}"
    headers = waitlisted_headers()
    async with api_client(settings, pool, FakeLlm()) as api:
        patched = await api.client.patch(path, json={"price_cents": NEW_PRICE}, headers=headers)
        deleted = await api.client.delete(path, headers=headers)
        listed = await api.client.get("/api/products?mine=true", headers=headers)
        summary = await api.client.get("/api/analytics/summary", headers=headers)
        public = await api.client.get("/api/products", headers=headers)
    for response in (patched, deleted, listed):
        assert response.status_code == FORBIDDEN
        assert response.json()["error"] == "waitlisted"
    assert summary.status_code == FORBIDDEN
    assert summary.json()["error"] == "forbidden"
    assert public.status_code == OK_STATUS
    assert await pool.fetchval("select count(*) from products") == 1


def test_upload_visibility_is_private_unless_admin() -> None:
    assert upload_visibility(AuthUser(id=ADMIN_ID, role="admin")) == "public"
    assert upload_visibility(AuthUser(id=DEMO_ID, role="demo")) == "private"
    assert upload_visibility(AuthUser(id=WAITLISTED_ID, role="waitlisted")) == "private"


async def test_product_has_no_created_by(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID)
    async with api_client(settings, pool, FakeLlm()) as api:
        single = await api.client.get(f"/api/products/{product_id}")
        page = await api.client.get("/api/products")
    assert "created_by" not in single.json()
    assert "created_by" not in page.json()["items"][0]
    assert single.json()["is_mine"] is False


async def test_is_mine_true_only_for_owner(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID)
    path = f"/api/products/{product_id}"
    async with api_client(settings, pool, FakeLlm()) as api:
        owner = await api.client.get(path, headers=demo_headers())
        stranger = await api.client.get(path, headers=other_demo_headers())
        anonymous = await api.client.get(path)
        owner_page = await api.client.get("/api/products", headers=demo_headers())
        stranger_page = await api.client.get("/api/products", headers=other_demo_headers())
        anonymous_page = await api.client.get("/api/products")
    assert owner.json()["is_mine"] is True
    assert stranger.json()["is_mine"] is False
    assert anonymous.json()["is_mine"] is False
    assert owner_page.json()["items"][0]["is_mine"] is True
    assert stranger_page.json()["items"][0]["is_mine"] is False
    assert anonymous_page.json()["items"][0]["is_mine"] is False


async def test_mine_listing_marks_admin_rows_owned_only_by_their_creator(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await insert_fixture_product(pool, created_by=ADMIN_ID, image_key="a.webp")
    await insert_fixture_product(pool, created_by=DEMO_ID, visibility="private", image_key="b.webp")
    async with api_client(settings, pool, FakeLlm()) as api:
        admin = await api.client.get("/api/products?mine=true", headers=admin_headers())
        demo = await api.client.get("/api/products?mine=true", headers=demo_headers())
    assert mine_flags(admin.json()) == [False, True]
    assert mine_flags(demo.json()) == [True]


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
async def test_modifying_a_strangers_private_product_is_the_same_404_as_missing(
    method: str, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID, visibility="private")
    async with api_client(settings, pool, FakeLlm()) as api:
        stranger = await api.client.request(
            method,
            f"/api/products/{product_id}",
            json={"price_cents": NEW_PRICE},
            headers=other_demo_headers(),
        )
        missing = await api.client.request(
            method,
            f"/api/products/{uuid4()}",
            json={"price_cents": NEW_PRICE},
            headers=other_demo_headers(),
        )
    assert stranger.status_code == missing.status_code == NOT_FOUND
    assert stranger.json()["error"] == missing.json()["error"]
    assert stranger.json()["message"] == missing.json()["message"]
    assert await pool.fetchval("select count(*) from products") == 1


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
async def test_modifying_a_strangers_public_product_stays_403(
    method: str, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.request(
            method,
            f"/api/products/{product_id}",
            json={"price_cents": NEW_PRICE},
            headers=other_demo_headers(),
        )
    assert response.status_code == FORBIDDEN
    assert response.json()["error"] == "forbidden"


async def test_mine_lists_owned_for_demo_and_everything_for_admin(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await insert_fixture_product(pool, created_by=DEMO_ID, visibility="private", image_key="a.webp")
    await insert_fixture_product(pool, created_by=DEMO_ID, image_key="b.webp")
    await insert_fixture_product(pool, created_by=ADMIN_ID, image_key="c.webp")
    await insert_fixture_product(
        pool, created_by=OTHER_DEMO_ID, visibility="private", image_key="d.webp"
    )
    async with api_client(settings, pool, FakeLlm()) as api:
        demo = await api.client.get("/api/products?mine=true", headers=demo_headers())
        admin = await api.client.get("/api/products?mine=true", headers=admin_headers())
        public = await api.client.get("/api/products")
    assert demo.json()["total"] == TWO_PRODUCTS
    assert admin.json()["total"] == FOUR_PRODUCTS
    assert public.json()["total"] == TWO_PRODUCTS


async def test_mine_requires_a_token(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        anonymous = await api.client.get("/api/products", params={"mine": "true"})
        bad = await api.client.get("/api/products", headers={"Authorization": "Bearer nope"})
    assert anonymous.status_code == UNAUTHORIZED
    assert bad.status_code == UNAUTHORIZED


async def test_upload_without_token_is_json_401(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_upload(api, colour_image(1), {})
    assert response.status_code == UNAUTHORIZED
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["error"] == "unauthorized"


async def test_sixth_upload_in_an_hour_is_429(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    responses = [enrichment()] * UPLOAD_LIMIT
    async with api_client(settings, pool, FakeLlm(enrich_script(*responses))) as api:
        for index in range(UPLOAD_LIMIT):
            first = await post_upload(api, colour_image(index + 1), demo_headers())
            assert parse_sse(first.text)[-1].event == "done"
        response = await post_upload(api, colour_image(UPLOAD_LIMIT + 1), demo_headers())
    assert response.status_code == TOO_MANY
    assert response.json()["error"] == "rate_limited"


async def test_over_budget_upload_is_a_json_503_without_a_stream(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    capped = settings.model_copy(update={"daily_budget_microusd": TINY_BUDGET})
    await seed_budget_day(pool, utc_today(), spent=TINY_BUDGET, reserved=0)
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(capped, pool, llm) as api:
        response = await post_upload(api, colour_image(1), demo_headers())
    assert response.status_code == UNAVAILABLE
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["error"] == "budget_exceeded"
    assert llm.calls == []


async def test_demo_at_cap_gets_demo_limit_reached(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    for _ in range(DEMO_PRODUCT_CAP):
        await insert_fixture_product(pool, created_by=DEMO_ID)
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        response = await post_upload(api, colour_image(1), demo_headers())
        admin = await post_upload(api, colour_image(2), admin_headers())
    assert response.status_code == TOO_MANY
    assert response.json()["error"] == "demo_limit_reached"
    assert response.headers["content-type"].startswith("application/json")
    assert parse_sse(admin.text)[-1].event == "done"


async def test_bad_upload_is_json_before_stream(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_upload(api, b"not an image", demo_headers())
        wrong_type = await post_upload(api, colour_image(1), demo_headers(), "image/gif")
    assert response.status_code == UNSUPPORTED
    assert response.json()["error"] == "unsupported_image"
    assert wrong_type.status_code == UNSUPPORTED


async def test_second_identical_upload_is_json_409(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm(enrich_script(enrichment(), enrichment()))
    async with api_client(settings, pool, llm) as api:
        first = await post_upload(api, colour_image(1), demo_headers())
        second = await post_upload(api, colour_image(1), demo_headers())
    assert parse_sse(first.text)[-1].event == "done"
    assert second.status_code == CONFLICT
    assert second.headers["content-type"].startswith("application/json")
    assert second.json()["error"] == "duplicate_image"
    assert second.json()["message"] == "you already uploaded this"
    assert llm.calls == ["enrich", "embed"]


@pytest.mark.parametrize("field", ["price_cents", "inventory_count"])
async def test_over_bound_upload_is_422_before_stream(
    field: str, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    form = upload_form()
    form[field] = str(MAX_INT4 + 1)
    files = {"image": ("table.png", colour_image(1), "image/png")}
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.post(
            UPLOAD_PATH, files=files, data=form, headers=demo_headers()
        )
    assert response.status_code == UNPROCESSABLE
    assert response.json()["error"] == "invalid_request"


async def test_pixel_flood_upload_is_json_415(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    flood = encode_flat_png(FLOOD_SIZE)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_upload(api, flood, demo_headers())
    assert response.status_code == UNSUPPORTED
    assert response.json()["error"] == "unsupported_image"


async def test_pipeline_failure_becomes_error_event(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_upload(api, colour_image(1), demo_headers())
    frames = parse_sse(response.text)
    assert response.status_code == OK_STATUS
    assert frames[-1].event == "error"
    assert frames[-1].data["error"] == "llm_unavailable"
    assert frames[-1].data["trace_id"] == response.headers["x-trace-id"]


@pytest.mark.parametrize(
    ("outcome", "code"),
    [
        (LlmTimeout("slow"), "enrich_unavailable"),
        (enrichment(is_safe=False), "unsafe_image"),
    ],
)
async def test_failed_gate_is_error_event_and_writes_nothing(
    outcome: LlmTimeout | Enrichment,
    code: str,
    settings: Settings,
    pool: asyncpg.Pool,
    redis: RedisClient,
) -> None:
    llm = FakeLlm(enrich_script(outcome))
    async with api_client(settings, pool, llm) as api:
        response = await post_upload(api, colour_image(1), demo_headers())
        keys = await all_keys(api.deps.storage, "catalog/")
    frames = parse_sse(response.text)
    assert frames[-1].event == "error"
    assert frames[-1].data["error"] == code
    assert await pool.fetchval("select count(*) from products") == 0
    assert keys == []
    assert "embed" not in llm.calls


@pytest.mark.parametrize("owner", [ADMIN_ID, None])
async def test_demo_patch_on_foreign_product_is_403(
    owner: UUID | None, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=owner)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.patch(
            f"/api/products/{product_id}", json={"price_cents": NEW_PRICE}, headers=demo_headers()
        )
    assert response.status_code == FORBIDDEN
    assert response.json()["error"] == "forbidden"


async def test_price_only_patch_is_single_done_without_llm(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID)
    llm = FakeLlm()
    async with api_client(settings, pool, llm) as api:
        response = await api.client.patch(
            f"/api/products/{product_id}",
            json={"price_cents": NEW_PRICE, "inventory_count": NEW_STOCK},
            headers=demo_headers(),
        )
    frames = parse_sse(response.text)
    assert event_names(frames) == ["done"]
    assert frames[0].data == {"product_id": str(product_id)}
    assert llm.calls == []
    product = await get_product(pool, product_id)
    assert (product.price_cents, product.inventory_count) == (NEW_PRICE, NEW_STOCK)


async def test_patch_over_the_edit_limit_is_429_without_an_embed(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await redis.set(f"rl:edit:u:{DEMO_ID}:0", str(EDIT_LIMIT))
    llm = FakeLlm()
    async with api_client(settings, pool, llm) as api:
        product_id = await seed_stored(api, DEMO_ID, pool)
        response = await api.client.patch(
            f"/api/products/{product_id}", json={"title": NEW_TITLE}, headers=demo_headers()
        )
    assert response.status_code == TOO_MANY
    assert response.json()["error"] == "rate_limited"
    assert llm.calls == []


async def test_text_patch_streams_edit_and_updates_row(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = FakeLlm()
    async with api_client(settings, pool, llm) as api:
        product_id = await seed_stored(api, DEMO_ID, pool)
        response = await api.client.patch(
            f"/api/products/{product_id}",
            json={"title": NEW_TITLE, "details": NEW_DETAILS, "price_cents": NEW_PRICE},
            headers=demo_headers(),
        )
    frames = parse_sse(response.text)
    skipped: list[str] = []
    for frame in frames:
        if frame.event == "step" and frame.data["status"] == "skipped":
            skipped.append(frame.data["step"])
    assert skipped == list(EDIT_SKIPPED)
    assert frames[-1].event == "done"
    assert llm.calls == ["embed"]
    product = await get_product(pool, product_id)
    assert (product.title, product.details, product.price_cents) == (
        NEW_TITLE,
        NEW_DETAILS,
        NEW_PRICE,
    )


@pytest.mark.parametrize("field", ["details", "description"])
async def test_patch_to_empty_string_clears_the_field(
    field: str, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        product_id = await seed_stored(api, DEMO_ID, pool, details="old", description="old")
        response = await api.client.patch(
            f"/api/products/{product_id}", json={field: ""}, headers=demo_headers()
        )
    assert parse_sse(response.text)[-1].event == "done"
    stored = await pool.fetchval(f"select {field} from products where id = $1", product_id)
    assert stored == ""


class TextRecordingLlm(FakeLlm):
    embedded: str | None = None

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        self.embedded = text
        return await super().embed(text, image_webp)


@pytest.mark.parametrize("blank", ["", "   "])
async def test_patch_with_a_blank_brand_clears_it_and_the_embedding_text(
    blank: str, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = TextRecordingLlm()
    async with api_client(settings, pool, llm) as api:
        product_id = await seed_stored(api, DEMO_ID, pool, brand=NEW_BRAND)
        response = await api.client.patch(
            f"/api/products/{product_id}", json={"brand": blank}, headers=demo_headers()
        )
    assert parse_sse(response.text)[-1].event == "done"
    assert (await get_product(pool, product_id)).brand is None
    assert llm.embedded == "Bish1 Walnut Side Table"


@pytest.mark.parametrize("extra", [{}, {"brand": None}])
async def test_patch_without_a_brand_keeps_it(
    extra: dict[str, object], settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    llm = TextRecordingLlm()
    async with api_client(settings, pool, llm) as api:
        product_id = await seed_stored(api, DEMO_ID, pool, brand=NEW_BRAND)
        response = await api.client.patch(
            f"/api/products/{product_id}",
            json={"title": NEW_TITLE, **extra},
            headers=demo_headers(),
        )
    assert parse_sse(response.text)[-1].event == "done"
    assert (await get_product(pool, product_id)).brand == NEW_BRAND
    assert llm.embedded == f"{NEW_TITLE}, {NEW_BRAND}"


async def test_text_edits_from_the_same_stale_copy_both_survive(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        product_id = await seed_stored(api, ADMIN_ID, pool)
        admin = AuthUser(id=ADMIN_ID, role="admin")
        stale_brand_edit = await patch_events(
            api.deps, admin, product_id, ProductPatch(brand=NEW_BRAND)
        )
        title_edit = await patch_events(api.deps, admin, product_id, ProductPatch(title=NEW_TITLE))
        async for _ in title_edit:
            pass
        async for _ in stale_brand_edit:
            pass
    product = await get_product(pool, product_id)
    assert (product.title, product.brand) == (NEW_TITLE, NEW_BRAND)


async def test_admin_can_patch_anything(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.patch(
            f"/api/products/{product_id}", json={"price_cents": NEW_PRICE}, headers=admin_headers()
        )
    assert parse_sse(response.text)[-1].event == "done"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": ""},
        {"title": TOO_LONG_TITLE},
        {"price_cents": -1},
        {"inventory_count": -1},
        {"price_cents": MAX_INT4 + 1},
        {"inventory_count": MAX_INT4 + 1},
        {"brand": None},
    ],
)
async def test_invalid_patch_is_422(
    body: dict[str, object], settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.patch(
            f"/api/products/{product_id}", json=body, headers=demo_headers()
        )
    assert response.status_code == UNPROCESSABLE
    assert response.json()["error"] == "invalid_request"


@pytest.mark.parametrize("field", ["title", "brand"])
async def test_upload_text_with_nul_is_422_before_any_llm_call(
    field: str, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    form = upload_form()
    form[field] = "Bish1\x00 Table"
    files = {"image": ("table.png", colour_image(1), "image/png")}
    llm = FakeLlm(enrich_script(enrichment()))
    async with api_client(settings, pool, llm) as api:
        response = await api.client.post(
            UPLOAD_PATH, files=files, data=form, headers=demo_headers()
        )
    assert response.status_code == UNPROCESSABLE
    assert response.json()["error"] == "invalid_request"
    assert llm.calls == []


@pytest.mark.parametrize("field", ["title", "brand", "details", "description"])
async def test_patch_text_with_nul_is_422_before_any_llm_call(
    field: str, settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID)
    llm = FakeLlm()
    async with api_client(settings, pool, llm) as api:
        response = await api.client.patch(
            f"/api/products/{product_id}", json={field: "Bish1\x00"}, headers=demo_headers()
        )
    assert response.status_code == UNPROCESSABLE
    assert response.json()["error"] == "invalid_request"
    assert llm.calls == []


async def test_patch_missing_product_is_json_404(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.patch(
            f"/api/products/{uuid4()}", json={"price_cents": NEW_PRICE}, headers=admin_headers()
        )
    assert response.status_code == NOT_FOUND
    assert response.headers["content-type"].startswith("application/json")


async def test_delete_removes_row_and_stored_file(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        product_id = await seed_stored(api, DEMO_ID, pool)
        response = await api.client.delete(f"/api/products/{product_id}", headers=demo_headers())
        assert response.status_code == NO_CONTENT
        assert response.content == b""
        with pytest.raises(NotFound):
            await get_product(pool, product_id)
        with pytest.raises(NotFound):
            await api.deps.storage.get(STORED_KEY)


async def test_delete_uses_edit_quota(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    await redis.set(f"rl:edit:u:{DEMO_ID}:0", str(EDIT_LIMIT))
    async with api_client(settings, pool, FakeLlm()) as api:
        product_id = await seed_stored(api, DEMO_ID, pool)
        response = await api.client.delete(f"/api/products/{product_id}", headers=demo_headers())
    assert response.status_code == TOO_MANY
    assert response.json()["error"] == "rate_limited"
    assert (await get_product(pool, product_id)).id == product_id


async def test_delete_survives_storage_failure(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse(_: str) -> None:
        raise StorageFailure("bish1 bucket unreachable")

    async with api_client(settings, pool, FakeLlm()) as api:
        product_id = await seed_stored(api, DEMO_ID, pool)
        monkeypatch.setattr(api.deps.storage, "delete", refuse)
        response = await api.client.delete(f"/api/products/{product_id}", headers=demo_headers())
    assert response.status_code == NO_CONTENT
    with pytest.raises(NotFound):
        await get_product(pool, product_id)


async def test_delete_does_not_hide_unexpected_storage_bugs(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def explode(_: str) -> None:
        raise RuntimeError("bish1 bug")

    async with api_client(settings, pool, FakeLlm()) as api:
        product_id = await seed_stored(api, DEMO_ID, pool)
        monkeypatch.setattr(api.deps.storage, "delete", explode)
        response = await api.client.delete(f"/api/products/{product_id}", headers=demo_headers())
    assert response.status_code == INTERNAL
    assert response.json()["error"] == "internal_error"


async def test_delete_rules(settings: Settings, pool: asyncpg.Pool, redis: RedisClient) -> None:
    product_id = await insert_fixture_product(pool, created_by=ADMIN_ID)
    async with api_client(settings, pool, FakeLlm()) as api:
        anonymous = await api.client.delete(f"/api/products/{product_id}")
        forbidden = await api.client.delete(f"/api/products/{product_id}", headers=demo_headers())
        missing = await api.client.delete(f"/api/products/{uuid4()}", headers=admin_headers())
    assert (anonymous.status_code, forbidden.status_code) == (UNAUTHORIZED, FORBIDDEN)
    assert missing.status_code == NOT_FOUND
    assert (await get_product(pool, product_id)).id == product_id


async def test_public_list_and_get(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=ADMIN_ID)
    async with api_client(settings, pool, FakeLlm()) as api:
        listed = await api.client.get("/api/products", params={"limit": 1})
        single = await api.client.get(f"/api/products/{product_id}")
        missing = await api.client.get(f"/api/products/{uuid4()}")
        too_big = await api.client.get("/api/products", params={"limit": OVER_PAGE_SIZE})
        negative = await api.client.get("/api/products", params={"offset": -1})
        over_offset = await api.client.get("/api/products", params={"offset": OVER_OFFSET})
        edge_offset = await api.client.get("/api/products", params={"offset": MAX_OFFSET_OK})
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == str(product_id)
    assert single.json()["id"] == str(product_id)
    assert missing.status_code == NOT_FOUND
    assert too_big.status_code == UNPROCESSABLE
    assert negative.status_code == UNPROCESSABLE
    assert over_offset.status_code == UNPROCESSABLE
    assert edge_offset.status_code == OK_STATUS


async def test_oversized_upload_is_json_413(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await post_upload(api, b"\0" * (MAX_UPLOAD_BYTES + 1), demo_headers())
    assert response.status_code == TOO_LARGE
    assert response.json()["error"] == "upload_too_large"


async def test_demo_delete_of_abo_row_is_403(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=None, source="abo")
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.delete(f"/api/products/{product_id}", headers=demo_headers())
    assert response.status_code == FORBIDDEN
    assert (await get_product(pool, product_id)).id == product_id


async def test_failed_edit_leaves_price_unchanged(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    async with api_client(settings, pool, EmbedDownLlm()) as api:
        product_id = await seed_stored(api, DEMO_ID, pool)
        before = await get_product(pool, product_id)
        response = await api.client.patch(
            f"/api/products/{product_id}",
            json={"title": NEW_TITLE, "price_cents": NEW_PRICE},
            headers=demo_headers(),
        )
    frames = parse_sse(response.text)
    after = await get_product(pool, product_id)
    assert frames[-1].event == "error"
    assert frames[-1].data["error"] == "llm_unavailable"
    assert after.price_cents == before.price_cents
    assert after.title == before.title


async def test_text_edit_of_overlong_stored_title_is_422(
    settings: Settings, pool: asyncpg.Pool, redis: RedisClient
) -> None:
    product_id = await insert_fixture_product(pool, created_by=DEMO_ID, title=OVERLONG_TITLE)
    async with api_client(settings, pool, FakeLlm()) as api:
        response = await api.client.patch(
            f"/api/products/{product_id}", json={"details": NEW_DETAILS}, headers=demo_headers()
        )
    assert response.status_code == UNPROCESSABLE
    assert response.json()["error"] == "invalid_product_data"
