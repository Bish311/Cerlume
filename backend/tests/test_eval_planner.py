import pytest

from app.core.errors import EvalFailure
from eval.planner import SLICE_WEIGHTS, WEIGHT_TOTAL, plan_queries, slice_counts
from eval.schemas import SLICES, AboProduct, QueryRow
from scripts.abo_alt_images import alt_image_ids
from tests.eval_support import COLOURS, MATERIALS, abo_products, alt_images, product_combos

SEED = 11
OTHER_SEED = 12
TOTAL = 100
ODD_TOTAL = 37
PRICE_STEP_CENTS = 1000
TOP_GRADE = 2


def planned(total: int = TOTAL, seed: int = SEED) -> list[QueryRow]:
    products = abo_products()
    return plan_queries(products, product_combos(products), alt_images(products), total, seed)


def rows_of(rows: list[QueryRow], name: str) -> list[QueryRow]:
    chosen: list[QueryRow] = []
    for row in rows:
        if row.slice == name:
            chosen.append(row)
    return chosen


def test_slice_counts_follow_the_weights_and_sum_to_the_total() -> None:
    assert sum(SLICE_WEIGHTS.values()) == WEIGHT_TOTAL
    assert slice_counts(TOTAL) == SLICE_WEIGHTS
    assert sum(slice_counts(ODD_TOTAL).values()) == ODD_TOTAL


def test_plan_builds_every_slice_with_unique_ids() -> None:
    rows = planned()
    counts = slice_counts(TOTAL)
    for name in SLICES:
        assert len(rows_of(rows, name)) == counts[name]
    ids: set[str] = set()
    for row in rows:
        ids.add(row.id)
    assert len(ids) == TOTAL


def test_plan_is_deterministic_and_seed_sensitive() -> None:
    assert planned() == planned()
    assert planned() != planned(seed=OTHER_SEED)


def test_image_queries_use_alternative_images_only() -> None:
    products = abo_products()
    by_id: dict[str, AboProduct] = {}
    for product in products:
        by_id[product.id] = product
    rows = rows_of(planned(), "image") + rows_of(planned(), "image_text")
    assert rows
    for row in rows:
        assert row.image_product_id is not None
        source = by_id[row.image_product_id].source_id
        assert row.image_id in alt_images(products)[source]
        assert row.relevant == {row.image_product_id: TOP_GRADE}


def test_image_text_rows_carry_attribute_text() -> None:
    for row in rows_of(planned(), "image_text"):
        colour, material, _ = row.query.split(" ", 2)
        assert colour in COLOURS
        assert material in MATERIALS


def test_price_rows_cap_the_price_and_seed_only_products_within_it() -> None:
    by_id: dict[str, AboProduct] = {}
    for product in abo_products():
        by_id[product.id] = product
    for row in rows_of(planned(), "price"):
        limit = int(row.query.rsplit("$", 1)[1]) * 100
        assert limit % PRICE_STEP_CENTS == 0
        assert row.relevant
        for product_id in row.relevant:
            assert by_id[product_id].price_cents <= limit


def test_no_answer_rows_match_no_existing_combination() -> None:
    products = abo_products()
    existing = product_combos(products)
    for row in rows_of(planned(), "no_answer"):
        colour, material, category = row.query.split(" ", 2)
        assert (category.replace(" ", "-"), colour, material) not in existing
        assert row.relevant == {}


def test_plan_fails_early_when_a_slice_cannot_be_filled() -> None:
    products = abo_products()[:10]
    with pytest.raises(EvalFailure):
        plan_queries(products, product_combos(products), alt_images(products), TOTAL, SEED)


def test_no_answer_needs_enough_absent_combinations() -> None:
    products = abo_products()
    everything = product_combos(products)
    for category in ("lamp", "sofa", "side-table", "rug"):
        for colour in ("black", "white", "grey", "beige", "brown"):
            for material in ("wood", "metal", "fabric", "leather"):
                everything.add((category, colour, material))
    with pytest.raises(EvalFailure):
        plan_queries(products, everything, alt_images(products), TOTAL, SEED)


def test_alt_image_ids_exclude_the_main_image_and_stop_when_done() -> None:
    lines = [
        '{"item_id": "A1", "main_image_id": "m1", "other_image_id": ["m1", "x1", "x2", "x1"]}',
        "not json",
        '{"item_id": "Z9", "main_image_id": "m9", "other_image_id": ["z"]}',
        '{"item_id": "B2", "main_image_id": "m2"}',
        '{"item_id": "A1", "main_image_id": "m1", "other_image_id": ["late"]}',
    ]
    found = alt_image_ids(lines, {"A1", "B2"})
    assert found == {"A1": ["x1", "x2"], "B2": []}
