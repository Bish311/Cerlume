import json

from app.ingestion.vocab import CATEGORY
from scripts.abo_known import PRODUCT_CATEGORY
from scripts.abo_listings import TARGET_PRODUCT_TYPES, AboItem, parse_listing
from scripts.abo_quota import select_quota
from scripts.abo_quota_table import QUOTA_GROUPS, WIDER_PRODUCT_TYPES
from scripts.abo_select import select_items

WIDER_TOTAL = 700
GROUP_TOTALS = {
    "fashion": 200,
    "stationery": 100,
    "camping": 77,
    "kitchen": 130,
    "electronics": 130,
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
