import json
from hashlib import sha256
from pathlib import Path

import pytest

from app.catalog.schemas import MAX_TITLE_CHARS
from app.ingestion.schemas import MAX_KNOWN_VALUE_CHARS
from app.ingestion.vocab import CATEGORY
from scripts.abo_known import PRODUCT_CATEGORY
from scripts.abo_listings import TARGET_PRODUCT_TYPES, AboItem, parse_listing
from scripts.abo_quota_table import WIDER_PRODUCT_TYPES
from scripts.abo_select import (
    PRICE_MAX_CENTS,
    PRICE_MIN_CENTS,
    STOCK_MAX,
    price_and_stock,
    select_items,
    spread_key,
)

FIXTURE = Path(__file__).parent / "fixtures" / "abo_listings_sample.json"
SAMPLE_ITEM_COUNT = 7
SAMPLE_ORDER = ["B0CH02", "B0SF02", "B0TB01", "B0LP01", "B0CH03", "B0SF01", "B0CH01"]
SAMPLE_PRICE_IDS = ("B07X", "B0CH01", "B0SF02", "", "Bish1")
MANY_IDS = 300
SHARED_IMAGE_IDS = ("B0Bish0", "B0Bish1", "B0Bish2", "B0Bish3", "B0Bish4")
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


def test_html_codes_in_title_and_brand_are_decoded() -> None:
    item = parse_listing(
        listing(
            item_name=[{"language_tag": "en_US", "value": "Bish1 D&eacute;cor Chair &amp; Stool"}],
            brand=[{"language_tag": "en_US", "value": "Bishwayan &amp; Co"}],
        )
    )
    assert item is not None
    assert (item.title, item.brand) == ("Bish1 D\u00e9cor Chair & Stool", "Bishwayan & Co")


def test_html_codes_are_decoded_before_the_title_is_cut() -> None:
    title = "&amp;" + "a" * (MAX_TITLE_CHARS - 1)
    item = parse_listing(listing(item_name=[{"language_tag": "en_US", "value": title}]))
    assert item is not None
    assert item.title == "&" + "a" * (MAX_TITLE_CHARS - 1)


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


def test_standardized_colour_beats_the_free_text_value() -> None:
    entry = {
        "language_tag": "en_US",
        "value": "Dark Walnut Finish",
        "standardized_values": ["Brown"],
    }
    item = parse_listing(listing(color=[entry]))
    assert item is not None
    assert item.known == {"colour": "Brown"}


def test_standardized_colour_is_found_in_a_later_english_entry() -> None:
    plain = {"language_tag": "en_GB", "value": "Walnut"}
    rich = {"language_tag": "en_US", "value": "Walnut", "standardized_values": ["Brown"]}
    other = {"language_tag": "es_US", "standardized_values": ["Azul"]}
    item = parse_listing(listing(color=[other, plain, rich]))
    assert item is not None
    assert item.known == {"colour": "Brown"}


def test_non_english_standardized_colour_is_ignored() -> None:
    other = {"language_tag": "es_US", "value": "Azul", "standardized_values": ["Azul"]}
    plain = {"language_tag": "en_US", "value": "Navy"}
    item = parse_listing(listing(color=[other, plain]))
    assert item is not None
    assert item.known == {"colour": "Navy"}


def test_empty_standardized_values_fall_back_to_the_value() -> None:
    entry: dict[str, object] = {"language_tag": "en_US", "value": "Navy", "standardized_values": []}
    item = parse_listing(listing(color=[entry]))
    assert item is not None
    assert item.known == {"colour": "Navy"}


def test_style_outside_the_vocab_is_not_passed_on() -> None:
    item = parse_listing(listing(style=[{"language_tag": "en_US", "value": "Zigzag Loops"}]))
    assert item is not None
    assert item.known == {}


def test_style_inside_the_vocab_is_passed_on() -> None:
    item = parse_listing(listing(style=[{"language_tag": "en_US", "value": "Mid Century"}]))
    assert item is not None
    assert item.known == {"style": "Mid Century"}


@pytest.mark.parametrize(
    ("kind", "category"),
    [
        ("SOFA", "sofa"),
        ("RUG", "rug"),
        ("LAMP", "lamp"),
        ("BED", "bed"),
        ("DESK", "desk"),
        ("SHELF", "shelf"),
        ("HOME_MIRROR", "mirror"),
    ],
)
def test_one_to_one_product_types_set_the_category(kind: str, category: str) -> None:
    item = parse_listing(listing(product_type=[{"value": kind}]))
    assert item is not None
    assert item.known == {"category": category}


@pytest.mark.parametrize("kind", ["CHAIR", "TABLE", "OTTOMAN"])
def test_ambiguous_product_types_leave_the_category_to_the_model(kind: str) -> None:
    item = parse_listing(listing(product_type=[{"value": kind}]))
    assert item is not None
    assert "category" not in item.known


def test_category_map_uses_target_types_and_real_vocab_names() -> None:
    for kind, category in PRODUCT_CATEGORY.items():
        assert kind in TARGET_PRODUCT_TYPES + WIDER_PRODUCT_TYPES
        assert category in CATEGORY


def chair_lines(count: int, shared_image: bool = False) -> list[str]:
    lines: list[str] = []
    for number in range(count):
        image = "imgsame" if shared_image else f"img{number}"
        lines.append(listing(item_id=f"B0Bish{number}", main_image_id=image))
    return lines


def test_order_inside_a_type_follows_the_hash_of_the_item_id() -> None:
    ids = ids_of(select_items(chair_lines(30), 30))
    assert ids == sorted(ids, key=spread_key)
    assert ids != sorted(ids)


def test_spread_key_is_the_sha256_hex_of_the_item_id() -> None:
    assert spread_key("B0Bish1") == sha256(b"B0Bish1").hexdigest()


def test_smaller_limit_is_a_prefix_of_a_larger_one() -> None:
    lines = sample_lines() + chair_lines(40)
    small = select_items(lines, 6)
    large = select_items(lines, 30)
    assert small == large[:6]
    assert small == select_items(list(reversed(lines)), 6)


def test_items_sharing_a_main_image_are_chosen_once() -> None:
    items = select_items(chair_lines(5, shared_image=True), 5)
    assert len(items) == 1
    assert items[0].item_id == min(SHARED_IMAGE_IDS, key=spread_key)


def test_image_dedupe_looks_across_types() -> None:
    sofa = listing(item_id="B0Sofa", product_type=[{"value": "SOFA"}], main_image_id="imgsame")
    chair = listing(item_id="B0Chair", main_image_id="imgsame")
    assert len(select_items([sofa, chair], 5)) == 1
