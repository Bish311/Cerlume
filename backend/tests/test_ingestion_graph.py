import asyncio
from uuid import UUID, uuid4

import asyncpg
import pytest

from app.catalog.repo import get_product
from app.catalog.service import delete_product
from app.core.auth import AuthUser
from app.core.config import Settings
from app.core.errors import (
    BudgetExceeded,
    DuplicateImage,
    EnrichUnavailable,
    InvalidProductData,
    LlmOutputInvalid,
    LlmTimeout,
    LlmUnavailable,
    NotAProduct,
    NotFound,
    UnsafeImage,
    UnsupportedImage,
)
from app.core.logging import trace_id_var
from app.ingestion import nodes
from app.ingestion.graph import run_ingest
from app.ingestion.images import sha256_hex
from app.ingestion.schemas import StepEvent
from tests.fakes import FakeLlm
from tests.ingest_support import (
    EDIT_SKIPPED,
    STEP_ORDER,
    EmbedDownLlm,
    RecordingLlm,
    SlowEmbedLlm,
    build_deps,
    collect,
    enrich_script,
    enrichment,
    events_of,
    ingest_input,
    make_image,
)
from tests.storage_support import all_keys

RED = (200, 30, 30)
BLUE = (30, 30, 200)
COUNT_SQL = "select count(*) from products"
PRESET_TRACE = "trace-bish1"
OWNER_ONE = UUID("00000000-0000-4000-8000-0000000000d2")
OWNER_TWO = UUID("00000000-0000-4000-8000-0000000000d3")
SELECT_KEYS_SQL = "select image_key from products where created_by = $1"


def expected_create_events() -> list[StepEvent]:
    events: list[StepEvent] = []
    for step in STEP_ORDER:
        events.append(StepEvent(step=step, status="running", detail=""))
        events.append(StepEvent(step=step, status="done", detail=""))
    return events


def step_pairs(events: list[StepEvent]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for event in events:
        pairs.append((event.step, event.status))
    return pairs


def skipped_pairs() -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for step in EDIT_SKIPPED:
        pairs.append((step, "skipped"))
    return pairs


async def test_create_writes_row_with_vocab_values(settings: Settings, pool: asyncpg.Pool) -> None:
    image = make_image(RED)
    llm = FakeLlm(enrich_script(enrichment(colour="Teal-ish")))
    deps = build_deps(settings, pool, llm)
    items = await collect(deps, ingest_input(image))
    assert step_pairs(events_of(items)) == step_pairs(expected_create_events())
    product_id = items[-1]
    assert isinstance(product_id, UUID)
    product = await get_product(pool, product_id)
    assert product.colour == "other"
    assert product.category == "side-table"
    assert product.title == "Bish1 Walnut Side Table"
    sha = sha256_hex(image)
    key = f"catalog/shared/{sha}.webp"
    assert product.image_url.endswith(key)
    assert await deps.storage.get(key)
    row = await pool.fetchrow("select image_key, image_sha256 from products")
    assert row is not None
    assert row["image_key"] == key
    assert row["image_sha256"] == sha
    assert llm.calls == ["enrich", "embed"]


async def test_duplicate_image_raises(settings: Settings, pool: asyncpg.Pool) -> None:
    image = make_image(RED)
    llm = FakeLlm(enrich_script(enrichment(), enrichment()))
    deps = build_deps(settings, pool, llm)
    await collect(deps, ingest_input(image))
    with pytest.raises(DuplicateImage):
        await collect(deps, ingest_input(image))
    assert await pool.fetchval(COUNT_SQL) == 1
    assert llm.calls == ["enrich", "embed"]


async def test_same_image_from_two_owners_keeps_both_images(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    image = make_image(RED)
    llm = FakeLlm(enrich_script(enrichment(), enrichment()))
    deps = build_deps(settings, pool, llm)
    first = await collect(deps, ingest_input(image, created_by=OWNER_ONE))
    second = await collect(deps, ingest_input(image, created_by=OWNER_TWO))
    assert isinstance(first[-1], UUID)
    assert isinstance(second[-1], UUID)
    key_one = await pool.fetchval(SELECT_KEYS_SQL, OWNER_ONE)
    key_two = await pool.fetchval(SELECT_KEYS_SQL, OWNER_TWO)
    assert key_one != key_two
    assert await deps.storage.get(key_one)
    await delete_product(deps, AuthUser(id=OWNER_ONE, role="demo"), first[-1])
    assert await deps.storage.get(key_two)
    assert await pool.fetchval(COUNT_SQL) == 1


async def test_same_owner_duplicate_is_rejected(settings: Settings, pool: asyncpg.Pool) -> None:
    image = make_image(RED)
    llm = FakeLlm(enrich_script(enrichment(), enrichment()))
    deps = build_deps(settings, pool, llm)
    await collect(deps, ingest_input(image, created_by=OWNER_ONE))
    with pytest.raises(DuplicateImage):
        await collect(deps, ingest_input(image, created_by=OWNER_ONE))
    assert await pool.fetchval(COUNT_SQL) == 1


async def test_not_a_product_raises_and_writes_nothing(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    llm = FakeLlm(enrich_script(enrichment(is_product=False)))
    deps = build_deps(settings, pool, llm)
    with pytest.raises(NotAProduct):
        await collect(deps, ingest_input(make_image(RED)))
    assert await pool.fetchval(COUNT_SQL) == 0
    assert "embed" not in llm.calls
    assert await all_keys(deps.storage, "catalog/") == []


@pytest.mark.parametrize("failure", [LlmOutputInvalid("bad json"), LlmTimeout("slow")])
async def test_enrich_failure_rejects_upload(
    settings: Settings, pool: asyncpg.Pool, failure: LlmOutputInvalid | LlmTimeout
) -> None:
    llm = FakeLlm(enrich_script(failure))
    deps = build_deps(settings, pool, llm)
    with pytest.raises(EnrichUnavailable):
        await collect(deps, ingest_input(make_image(RED)))
    assert await pool.fetchval(COUNT_SQL) == 0
    assert "embed" not in llm.calls
    assert await all_keys(deps.storage, "catalog/") == []


async def test_unsafe_image_rejected_before_not_a_product(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    llm = FakeLlm(enrich_script(enrichment(is_safe=False, is_product=False)))
    deps = build_deps(settings, pool, llm)
    with pytest.raises(UnsafeImage):
        await collect(deps, ingest_input(make_image(RED)))
    assert await pool.fetchval(COUNT_SQL) == 0
    assert "embed" not in llm.calls
    assert await all_keys(deps.storage, "catalog/") == []


async def test_known_metadata_not_overwritten(settings: Settings, pool: asyncpg.Pool) -> None:
    llm = FakeLlm(enrich_script(enrichment(colour="white")))
    deps = build_deps(settings, pool, llm)
    data = ingest_input(make_image(RED), known={"colour": "black"})
    items = await collect(deps, data)
    product = await get_product(pool, UUID(str(items[-1])))
    assert product.colour == "black"
    assert product.material == "wood"


async def test_enrich_request_carries_vocab_enums(settings: Settings, pool: asyncpg.Pool) -> None:
    llm = RecordingLlm(enrich_script(enrichment()))
    deps = build_deps(settings, pool, llm)
    await collect(deps, ingest_input(make_image(RED)))
    schema = llm.schemas[0]
    assert schema is not None
    properties = schema["properties"]
    assert isinstance(properties, dict)
    assert "teal" not in properties["colour"]["enum"]
    assert "black" in properties["colour"]["enum"]


async def test_embed_failure_aborts_and_writes_nothing(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    llm = EmbedDownLlm(enrich_script(enrichment()))
    deps = build_deps(settings, pool, llm)
    with pytest.raises(LlmUnavailable):
        await collect(deps, ingest_input(make_image(RED)))
    assert await pool.fetchval(COUNT_SQL) == 0
    assert await all_keys(deps.storage, "catalog/") == []


async def test_edit_text_reembeds_without_enrich(settings: Settings, pool: asyncpg.Pool) -> None:
    create_deps = build_deps(settings, pool, FakeLlm(enrich_script(enrichment())))
    created = await collect(create_deps, ingest_input(make_image(RED)))
    product_id = UUID(str(created[-1]))
    before = await pool.fetchval("select embedding from products where id = $1", product_id)
    llm = FakeLlm()
    deps = build_deps(settings, pool, llm)
    data = ingest_input(
        None,
        product_id=product_id,
        known={"title": "Bish1 Oak Side Table", "details": "Two shelves"},
    )
    items = await collect(deps, data, "edit_text")
    assert llm.calls == ["embed"]
    assert items[-1] == product_id
    events = events_of(items)
    skipped = events[: len(EDIT_SKIPPED)]
    assert step_pairs(skipped) == skipped_pairs()
    assert step_pairs(events[len(EDIT_SKIPPED) :]) == [
        ("embed", "running"),
        ("embed", "done"),
        ("upsert", "running"),
        ("upsert", "done"),
    ]
    product = await get_product(pool, product_id)
    assert product.title == "Bish1 Oak Side Table"
    assert product.brand == "Bishwayan2 Works"
    assert product.details == "Two shelves"
    assert product.description == "A small walnut side table"
    assert product.colour == "brown"
    after = await pool.fetchval("select embedding from products where id = $1", product_id)
    assert after.to_list() != before.to_list()
    assert await pool.fetchval(COUNT_SQL) == 1


async def test_edit_text_requires_product_id(settings: Settings, pool: asyncpg.Pool) -> None:
    deps = build_deps(settings, pool, FakeLlm())
    with pytest.raises(InvalidProductData):
        await collect(deps, ingest_input(None), "edit_text")


async def test_edit_text_unknown_product_raises(settings: Settings, pool: asyncpg.Pool) -> None:
    deps = build_deps(settings, pool, FakeLlm())
    with pytest.raises(NotFound):
        await collect(deps, ingest_input(None, product_id=uuid4()), "edit_text")


async def test_create_without_image_raises(settings: Settings, pool: asyncpg.Pool) -> None:
    deps = build_deps(settings, pool, FakeLlm())
    with pytest.raises(InvalidProductData):
        await collect(deps, ingest_input(None))


async def test_create_rejects_unreadable_image(settings: Settings, pool: asyncpg.Pool) -> None:
    deps = build_deps(settings, pool, FakeLlm())
    with pytest.raises(UnsupportedImage):
        await collect(deps, ingest_input(b"not an image"))
    assert await pool.fetchval(COUNT_SQL) == 0


async def test_trace_id_set_when_empty_and_kept_when_present(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    empty = RecordingLlm(enrich_script(enrichment()))
    await collect(build_deps(settings, pool, empty), ingest_input(make_image(RED)))
    assert empty.trace_ids[0] != ""
    token = trace_id_var.set(PRESET_TRACE)
    try:
        kept = RecordingLlm(enrich_script(enrichment()))
        await collect(build_deps(settings, pool, kept), ingest_input(make_image(BLUE)))
    finally:
        trace_id_var.reset(token)
    assert kept.trace_ids == [PRESET_TRACE]


async def test_known_vocab_value_outside_vocab_keeps_model_value(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    llm = FakeLlm(enrich_script(enrichment(colour="blue")))
    deps = build_deps(settings, pool, llm)
    data = ingest_input(make_image(RED), known={"colour": "Navy Blue", "material": "Oak"})
    items = await collect(deps, data)
    product = await get_product(pool, UUID(str(items[-1])))
    assert product.colour == "blue"
    assert product.material == "wood"


@pytest.mark.parametrize("failure", [LlmUnavailable("down"), BudgetExceeded("spent")])
async def test_enrich_hard_failures_propagate(
    settings: Settings, pool: asyncpg.Pool, failure: LlmUnavailable | BudgetExceeded
) -> None:
    llm = FakeLlm(enrich_script(failure))
    deps = build_deps(settings, pool, llm)
    with pytest.raises(type(failure)):
        await collect(deps, ingest_input(make_image(RED)))
    assert await pool.fetchval(COUNT_SQL) == 0
    assert "embed" not in llm.calls


async def test_insert_time_duplicate_image_raises(
    settings: Settings, pool: asyncpg.Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = make_image(RED)
    deps = build_deps(settings, pool, FakeLlm(enrich_script(enrichment(), enrichment())))
    await collect(deps, ingest_input(image))

    async def find_nothing(conn: object, sha: str, owner: UUID | None) -> None:
        return None

    monkeypatch.setattr(nodes, "find_id_by_sha", find_nothing)
    with pytest.raises(DuplicateImage):
        await collect(deps, ingest_input(image))
    assert await pool.fetchval(COUNT_SQL) == 1


async def test_closing_iterator_cancels_running_node(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    llm = SlowEmbedLlm(enrich_script(enrichment()))
    deps = build_deps(settings, pool, llm)
    stream = run_ingest(deps, ingest_input(make_image(RED)), "create")
    async for item in stream:
        if isinstance(item, StepEvent) and (item.step, item.status) == ("embed", "running"):
            break
    await asyncio.wait_for(llm.started.wait(), timeout=5)
    await stream.aclose()
    assert llm.cancelled is True
    assert await pool.fetchval(COUNT_SQL) == 0


async def test_cancelling_consumer_cancels_running_node(
    settings: Settings, pool: asyncpg.Pool
) -> None:
    llm = SlowEmbedLlm(enrich_script(enrichment()))
    deps = build_deps(settings, pool, llm)
    task = asyncio.create_task(collect(deps, ingest_input(make_image(RED))))
    await asyncio.wait_for(llm.started.wait(), timeout=5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert llm.cancelled is True
    assert await pool.fetchval(COUNT_SQL) == 0
