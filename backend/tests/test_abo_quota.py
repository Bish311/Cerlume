import json
from pathlib import Path

import pytest

from app.core.errors import NotFound
from app.ingestion.vocab import CATEGORY
from scripts.abo_alt_images import offcatalog_candidate
from scripts.abo_known import PRODUCT_CATEGORY
from scripts.abo_listings import TARGET_PRODUCT_TYPES, AboItem, parse_listing
from scripts.abo_quota import select_quota
from scripts.abo_quota_table import QUOTA_GROUPS, WIDER_PRODUCT_TYPES, price_band
from scripts.abo_reserved import reserved_ids
from scripts.abo_select import (
    PRICE_ENDING_CENTS,
    PRICE_MAX_CENTS,
    PRICE_MIN_CENTS,
    price_and_stock,
    select_items,
)

WIDER_TOTAL = 744
GROUP_TOTALS = {
    "fashion": 220,
    "stationery": 100,
    "camping": 77,
    "kitchen": 142,
    "electronics": 142,
    "toys": 63,
}
SMALL_GROUPS = {"shoes": {"SHOES": 3, "HAT": 2}, "toys": {"TOY_FIGURE": 2}}
SUPPLY = 10
SAME_IMAGE_ITEMS = 2


def line(kind: str, number: int, image: str | None = None) -> str:
    record: dict[str, object] = {
        "item_id": f"B0Bish{kind}{number}",
        "item_name": [{"language_tag": "en_US", "value": f"Bish1 {kind} {number}"}],
        "product_type": [{"value": kind}],
        "main_image_id": image or f"img{kind}{number}",
    }
    return json.dumps(record)


def supply(kinds: dict[str, int]) -> list[str]:
    lines: list[str] = []
    for kind, count in kinds.items():
        for number in range(count):
            lines.append(line(kind, number))
    return lines


def count_types(items: list[AboItem]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        counts[item.product_type] = counts.get(item.product_type, 0) + 1
    return counts


def test_table_matches_the_owner_quotas() -> None:
    totals: dict[str, int] = {}
    for name, quotas in QUOTA_GROUPS.items():
        totals[name] = sum(quotas.values())
    assert totals == GROUP_TOTALS
    assert sum(totals.values()) == WIDER_TOTAL
    assert len(set(WIDER_PRODUCT_TYPES)) == len(WIDER_PRODUCT_TYPES)
    for kind in WIDER_PRODUCT_TYPES:
        assert kind not in TARGET_PRODUCT_TYPES


def test_quota_gives_each_type_its_count() -> None:
    items = select_quota(
        supply({"SHOES": SUPPLY, "HAT": SUPPLY, "TOY_FIGURE": SUPPLY}), SMALL_GROUPS
    )
    assert count_types(items) == {"SHOES": 3, "HAT": 2, "TOY_FIGURE": 2}


def test_shortfall_moves_to_the_largest_type_of_the_same_group() -> None:
    items = select_quota(supply({"SHOES": SUPPLY, "HAT": 1, "TOY_FIGURE": 1}), SMALL_GROUPS)
    assert count_types(items) == {"SHOES": 4, "HAT": 1, "TOY_FIGURE": 1}


def test_shortfall_never_crosses_groups() -> None:
    items = select_quota(supply({"SHOES": SUPPLY, "HAT": SUPPLY, "TOY_FIGURE": 1}), SMALL_GROUPS)
    assert count_types(items) == {"SHOES": 3, "HAT": 2, "TOY_FIGURE": 1}


def test_shortfall_with_a_dry_largest_type_falls_to_the_next_largest() -> None:
    items = select_quota(supply({"SHOES": 1, "HAT": SUPPLY}), SMALL_GROUPS)
    assert count_types(items) == {"SHOES": 1, "HAT": 4}


def test_types_outside_the_quotas_are_ignored() -> None:
    kinds = {"CHAIR": SUPPLY, "SHOES": SUPPLY, "HAT": SUPPLY, "TOY_FIGURE": SUPPLY}
    items = select_quota(supply(kinds), SMALL_GROUPS)
    assert count_types(items) == {"SHOES": 3, "HAT": 2, "TOY_FIGURE": 2}


def test_images_are_never_reused_across_types() -> None:
    lines = [line("SHOES", 1, "imgsame"), line("HAT", 1, "imgsame"), line("HAT", 2)]
    items = select_quota(lines, {"fashion": {"SHOES": 1, "HAT": 1}})
    images: list[str] = []
    for item in items:
        images.append(item.main_image_id)
    assert len(set(images)) == len(images) == SAME_IMAGE_ITEMS


def test_selection_is_deterministic_and_input_order_free() -> None:
    lines = supply({"SHOES": SUPPLY, "HAT": SUPPLY, "TOY_FIGURE": SUPPLY})
    forward = select_quota(lines, SMALL_GROUPS)
    assert forward == select_quota(list(reversed(lines)), SMALL_GROUPS)


def test_furniture_selection_still_ignores_the_wider_types() -> None:
    lines = supply({"SHOES": SUPPLY, "CHAIR": 2})
    assert count_types(select_items(lines, SUPPLY)) == {"CHAIR": 2}
    assert parse_listing(line("SHOES", 1)) is None
    assert parse_listing(line("SHOES", 1), WIDER_PRODUCT_TYPES) is not None


def test_category_hints_use_real_vocab_names_for_known_types() -> None:
    allowed = TARGET_PRODUCT_TYPES + WIDER_PRODUCT_TYPES
    for kind, category in PRODUCT_CATEGORY.items():
        assert kind in allowed
        assert category in CATEGORY
    assert PRODUCT_CATEGORY["BOOT"] == "boots"
    assert "KITCHEN" not in PRODUCT_CATEGORY


PRICE_BANDS = {
    "fashion": (1500, 19999),
    "stationery": (199, 3999),
    "camping": (1999, 39999),
    "kitchen": (499, 14999),
    "electronics": (799, 29999),
    "toys": (499, 7999),
}
FURNITURE_PRICES = {
    "B07X": (27699, 11),
    "B0CH01": (12599, 30),
    "B0SF02": (32399, 1),
    "": (18399, 20),
    "Bish1": (2799, 18),
}
PRICE_SAMPLES = 120
EVAL_ROWS = (
    '{"id": "no_answer-010", "query": "Bish1 case", "image_id": "imgres1", "relevant": {}}\n'
    '{"id": "text-001", "query": "Bish1 lamp", "relevant": {}}\n'
    '{"id": "image-001", "query": "x", "image_product_id": "uuid-1", "image_id": "imgres2"}\n'
)


def test_every_group_prices_inside_its_band_with_a_99_ending() -> None:
    for name, quotas in QUOTA_GROUPS.items():
        low, high = PRICE_BANDS[name]
        for kind in quotas:
            assert price_band(kind) == (low, high)
            for number in range(PRICE_SAMPLES):
                price, _ = price_and_stock(f"Bishwayan2-{kind}-{number}", price_band(kind))
                assert low <= price <= high
                assert price % 100 == PRICE_ENDING_CENTS


def test_furniture_prices_and_stock_are_unchanged() -> None:
    assert price_band("CHAIR") == (PRICE_MIN_CENTS, PRICE_MAX_CENTS)
    for item_id, expected in FURNITURE_PRICES.items():
        assert price_and_stock(item_id) == expected
        assert price_and_stock(item_id, price_band("SOFA")) == expected


def test_reserved_ids_come_from_every_image_id_in_the_eval_file(tmp_path: Path) -> None:
    path = tmp_path / "queries.jsonl"
    path.write_text(EVAL_ROWS, encoding="utf-8")
    assert reserved_ids(path) == {"imgres1", "imgres2"}


def test_missing_eval_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(NotFound):
        reserved_ids(tmp_path / "absent.jsonl")


def test_reserved_images_and_items_are_skipped_and_the_next_ones_fill_in() -> None:
    lines = supply({"SHOES": SUPPLY, "HAT": SUPPLY, "TOY_FIGURE": SUPPLY})
    plain = select_quota(lines, SMALL_GROUPS)
    taken = plain[0]
    reserved = {taken.main_image_id, plain[1].item_id}
    items = select_quota(lines, SMALL_GROUPS, reserved)
    assert len(items) == len(plain)
    for item in items:
        assert item.main_image_id not in reserved
        assert item.item_id not in reserved


def test_wider_types_are_in_the_catalogue_for_off_catalogue_picks() -> None:
    index = {"imgshoe": "a/b", "imgwheel": "a/c"}
    assert offcatalog_candidate(line("SHOES", 1, "imgshoe"), index) is None
    assert offcatalog_candidate(line("GARDEN_HOSE", 1, "imgwheel"), index) is not None
