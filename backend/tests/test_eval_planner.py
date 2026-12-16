import pytest

from app.core.errors import EvalFailure
from eval.planner import (
    NO_ANSWER_IMAGE_COUNT,
    SLICE_WEIGHTS,
    WEIGHT_TOTAL,
    Catalog,
    plan_queries,
    slice_counts,
)
from eval.schemas import SLICES, AboProduct, QueryRow
from scripts.abo_alt_images import OffCatalogImage, alt_image_ids, offcatalog_images
from tests.eval_support import (
    COLOURS,
    MATERIALS,
    abo_products,
    alt_images,
    off_catalog_images,
    product_combos,
)

SEED = 11
OTHER_SEED = 12
TOTAL = 100
ODD_TOTAL = 37
PRICE_STEP_CENTS = 1000
TOP_GRADE = 2


def catalog_for(products: list[AboProduct], off: list[OffCatalogImage] | None = None) -> Catalog:
    images = off_catalog_images() if off is None else off
    return Catalog(products, product_combos(products), alt_images(products), images)


def planned(total: int = TOTAL, seed: int = SEED) -> list[QueryRow]:
    products = abo_products()
    return plan_queries(catalog_for(products), total, seed)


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
        extra = NO_ANSWER_IMAGE_COUNT if name == "no_answer" else 0
        assert len(rows_of(rows, name)) == counts[name] + extra
    ids: set[str] = set()
    for row in rows:
        ids.add(row.id)
    assert len(ids) == TOTAL + NO_ANSWER_IMAGE_COUNT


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
        if row.image_id is not None:
            continue
        colour, material, category = row.query.split(" ", 2)
        assert (category.replace(" ", "-"), colour, material) not in existing
        assert row.relevant == {}


def test_plan_fails_early_when_a_slice_cannot_be_filled() -> None:
    products = abo_products()[:10]
    with pytest.raises(EvalFailure):
        plan_queries(catalog_for(products), TOTAL, SEED)


def test_no_answer_needs_enough_absent_combinations() -> None:
    products = abo_products()
    everything = product_combos(products)
    for category in ("lamp", "sofa", "side-table", "rug"):
        for colour in ("black", "white", "grey", "beige", "brown"):
            for material in ("wood", "metal", "fabric", "leather"):
                everything.add((category, colour, material))
    with pytest.raises(EvalFailure):
        plan_queries(
            Catalog(products, everything, alt_images(products), off_catalog_images()), TOTAL, SEED
        )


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


def test_off_catalogue_image_rows_have_no_product_and_no_relevant_items() -> None:
    rows: list[QueryRow] = []
    for row in rows_of(planned(), "no_answer"):
        if row.image_id is not None:
            rows.append(row)
    assert len(rows) == NO_ANSWER_IMAGE_COUNT
    for row in rows:
        assert row.image_product_id is None
        assert row.relevant == {}
        assert row.image_id is not None
        assert row.image_id.startswith("offimg")


def test_too_few_off_catalogue_images_fail_early() -> None:
    products = abo_products()
    with pytest.raises(EvalFailure):
        plan_queries(catalog_for(products, off_catalog_images()[:1]), TOTAL, SEED)


def listing(item_id: str, kind: str, image: str | None) -> str:
    image_part = "" if image is None else f', "main_image_id": "{image}"'
    return (
        f'{{"item_id": "{item_id}", "product_type": [{{"value": "{kind}"}}], '
        f'"item_name": [{{"language_tag": "en_US", "value": "Bish {item_id}"}}]{image_part}}}'
    )


def test_off_catalogue_images_skip_target_types_and_unknown_images() -> None:
    lines = [
        listing("T1", "CHAIR", "t1img"),
        listing("O1", "GARDEN_HOSE", "o1img"),
        listing("O2", "GARDEN_HOSE", "o2img"),
        listing("O3", "GARDEN_HOSE", None),
        listing("O4", "GARDEN_HOSE", "missing"),
        "not json",
    ]
    index = {"t1img": "a/t1", "o1img": "a/o1", "o2img": "a/o2"}
    found = offcatalog_images(lines, index, 5)
    found_ids: list[str] = []
    for item in found:
        found_ids.append(item.item_id)
    assert sorted(found_ids) == ["O1", "O2"]
    assert offcatalog_images(lines, index, 1) == offcatalog_images(list(reversed(lines)), index, 1)
    assert found[0].title.startswith("Bish ")
