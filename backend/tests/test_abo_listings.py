import json
from pathlib import Path

import pytest

from app.catalog.schemas import MAX_TITLE_CHARS
from app.ingestion.schemas import MAX_KNOWN_VALUE_CHARS
from scripts.abo_listings import (
    PRICE_MAX_CENTS,
    PRICE_MIN_CENTS,
    STOCK_MAX,
    TARGET_PRODUCT_TYPES,
    AboItem,
    parse_listing,
    price_and_stock,
    select_items,
)

FIXTURE = Path(__file__).parent / "fixtures" / "abo_listings_sample.json"
SAMPLE_ITEM_COUNT = 7
SAMPLE_ORDER = ["B0CH01", "B0SF01", "B0TB01", "B0LP01", "B0CH02", "B0SF02", "B0CH03"]
SAMPLE_PRICE_IDS = ("B07X", "B0CH01", "B0SF02", "", "Bish1")
MANY_IDS = 300
SELECT_LIMIT = 4
MIN_TYPES = 2
MIN_TARGETS = 6
MAX_TARGETS = 10
PRICE_ENDING = 99
PRICE_STEP = 100


def sample_lines() -> list[str]:
    records: list[dict[str, object]] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    lines: list[str] = []
    for record in records:
        lines.append(json.dumps(record))
    return lines


def ids_of(items: list[AboItem]) -> list[str]:
    ids: list[str] = []
    for item in items:
        ids.append(item.item_id)
    return ids


def types_of(items: list[AboItem]) -> set[str]:
    kinds: set[str] = set()
    for item in items:
        kinds.add(item.product_type)
    return kinds


def listing(**overrides: object) -> str:
    record: dict[str, object] = {
        "item_id": "B0TEST",
        "item_name": [{"language_tag": "en_US", "value": "Bish1 Test Chair"}],
        "product_type": [{"value": "CHAIR"}],
        "main_image_id": "img00",
    }
    record.update(overrides)
    return json.dumps(record)


def test_parse_picks_first_english_values() -> None:
    item = parse_listing(sample_lines()[1])
    assert item is not None
    assert (item.item_id, item.title, item.brand) == (
        "B0CH01",
        "Bish1 Lounge Chair",
        "Bishwayan Home",
    )
    assert (item.product_type, item.main_image_id) == ("CHAIR", "img01")
    assert item.known == {"colour": "Walnut", "material": "Wood", "style": "Modern"}


def test_parse_skips_non_english_values_and_allows_missing_brand() -> None:
    item = parse_listing(sample_lines()[5])
    assert item is not None
    assert item.title == "Bish1 Coffee Table"
    assert item.brand is None
    assert item.known == {}


def test_non_english_only_item_is_rejected() -> None:
    assert parse_listing(sample_lines()[8]) is None


def test_item_without_image_is_rejected() -> None:
    assert parse_listing(sample_lines()[9]) is None


def test_item_outside_target_types_is_rejected() -> None:
    assert parse_listing(sample_lines()[10]) is None


@pytest.mark.parametrize(
    "line",
    ["", "not json", "[]", "null", "{", '{"item_id": "B0TEST"}', '{"item_id": 7, "item_name": 3}'],
)
def test_malformed_or_incomplete_lines_return_none(line: str) -> None:
    assert parse_listing(line) is None


def test_long_title_is_cut_to_the_limit_and_right_stripped() -> None:
    title = "  " + "a" * (MAX_TITLE_CHARS - 2) + "   tail words"
    item = parse_listing(listing(item_name=[{"language_tag": "en_US", "value": title}]))
    assert item is not None
    assert item.title == "a" * (MAX_TITLE_CHARS - 2)


def test_long_known_value_is_cut_to_the_ingest_limit() -> None:
    long_value = "x" * (MAX_KNOWN_VALUE_CHARS + 50)
    item = parse_listing(listing(color=[{"language_tag": "en_US", "value": long_value}]))
    assert item is not None
    assert item.known == {"colour": "x" * MAX_KNOWN_VALUE_CHARS}


def test_select_is_balanced_and_covers_several_types() -> None:
    items = select_items(sample_lines(), SELECT_LIMIT)
    assert len(items) == SELECT_LIMIT
    assert len(types_of(items)) >= MIN_TYPES
    assert ids_of(items) == SAMPLE_ORDER[:SELECT_LIMIT]


def test_select_is_deterministic_and_keeps_duplicates_once() -> None:
    lines = sample_lines()
    forward = select_items(lines, 100)
    backward = select_items(list(reversed(lines)), 100)
    assert len(forward) == SAMPLE_ITEM_COUNT
    assert ids_of(forward) == SAMPLE_ORDER
    assert forward == backward


def test_select_handles_zero_limit() -> None:
    assert select_items(sample_lines(), 0) == []


def test_target_types_are_a_small_uppercase_set() -> None:
    assert MIN_TARGETS <= len(TARGET_PRODUCT_TYPES) <= MAX_TARGETS
    assert len(set(TARGET_PRODUCT_TYPES)) == len(TARGET_PRODUCT_TYPES)
    for value in TARGET_PRODUCT_TYPES:
        assert value == value.upper()


def test_price_and_stock_is_stable_and_in_bounds() -> None:
    assert price_and_stock("B07X") == price_and_stock("B07X")
    for item_id in SAMPLE_PRICE_IDS:
        price, stock = price_and_stock(item_id)
        assert PRICE_MIN_CENTS <= price <= PRICE_MAX_CENTS
        assert price % PRICE_STEP == PRICE_ENDING
        assert 0 <= stock <= STOCK_MAX


def test_price_and_stock_cover_the_whole_range_without_leaving_it() -> None:
    prices: set[int] = set()
    stocks: set[int] = set()
    for index in range(MANY_IDS):
        price, stock = price_and_stock(f"Bishwayan2-{index}")
        assert PRICE_MIN_CENTS <= price <= PRICE_MAX_CENTS
        assert price % PRICE_STEP == PRICE_ENDING
        assert 0 <= stock <= STOCK_MAX
        prices.add(price)
        stocks.add(stock)
    assert len(prices) > MANY_IDS // 2
    assert len(stocks) > STOCK_MAX // 2


@pytest.mark.parametrize("field", ["brand", "color", "material", "style"])
def test_null_list_fields_are_treated_as_empty(field: str) -> None:
    item = parse_listing(listing(**{field: None}))
    assert item is not None
    assert item.title == "Bish1 Test Chair"
    assert item.brand is None
    assert item.known == {}


def test_null_item_name_or_type_rejects_the_item() -> None:
    assert parse_listing(listing(item_name=None)) is None
    assert parse_listing(listing(product_type=None)) is None
