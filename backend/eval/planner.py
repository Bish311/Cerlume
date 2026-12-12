import random
from dataclasses import dataclass

from eval.image_rows import image_rows, image_text_rows
from eval.no_answer import no_answer_rows, off_catalogue_rows
from eval.schemas import (
    EVAL_SEED,
    SLICE_IMAGE,
    SLICE_IMAGE_TEXT,
    SLICE_NO_ANSWER,
    SLICE_PARAPHRASE,
    AboProduct,
    QueryRow,
    QuerySlice,
)
from eval.templates import (
    Combo,
    attribute_drafts,
    brand_drafts,
    draft_rows,
    price_rows,
)
from scripts.abo_alt_images import OffCatalogImage

SLICE_WEIGHTS: dict[QuerySlice, int] = {
    "exact_brand": 15,
    "attribute": 20,
    SLICE_PARAPHRASE: 15,
    "price": 15,
    SLICE_IMAGE: 15,
    SLICE_IMAGE_TEXT: 10,
    SLICE_NO_ANSWER: 10,
}
WEIGHT_TOTAL = 100
NO_ANSWER_IMAGE_COUNT = 6


def slice_counts(total: int) -> dict[QuerySlice, int]:
    counts: dict[QuerySlice, int] = {}
    assigned = 0
    for name, weight in SLICE_WEIGHTS.items():
        counts[name] = total * weight // WEIGHT_TOTAL
        assigned += counts[name]
    counts["attribute"] += total - assigned
    return counts


def shuffled(products: list[AboProduct], seed: int) -> list[AboProduct]:
    ordered = sorted(products, key=source_key)
    random.Random(seed).shuffle(ordered)
    return ordered


def source_key(product: AboProduct) -> str:
    return product.source_id


@dataclass(frozen=True)
class Catalog:
    products: list[AboProduct]
    existing: set[Combo]
    alt_ids: dict[str, list[str]]
    off_catalog: list[OffCatalogImage]


def plan_queries(catalog: Catalog, total: int, seed: int = EVAL_SEED) -> list[QueryRow]:
    alt_ids = catalog.alt_ids
    counts = slice_counts(total)
    pool = shuffled(catalog.products, seed)
    wanted = counts["attribute"] + counts[SLICE_PARAPHRASE] + counts["price"]
    attribute = attribute_drafts(pool, wanted)
    first = counts["attribute"]
    second = first + counts[SLICE_PARAPHRASE]
    rows = draft_rows("exact_brand", brand_drafts(pool, counts["exact_brand"]))
    rows += draft_rows("attribute", attribute[:first])
    rows += draft_rows(SLICE_PARAPHRASE, attribute[first:second])
    rows += price_rows(attribute[second:])
    rows += image_rows(pool, alt_ids, counts[SLICE_IMAGE], seed)
    rows += image_text_rows(pool[::-1], alt_ids, counts[SLICE_IMAGE_TEXT], seed)
    rows += no_answer_rows(catalog.existing, counts[SLICE_NO_ANSWER], seed)
    rows += off_catalogue_rows(catalog.off_catalog, NO_ANSWER_IMAGE_COUNT, counts[SLICE_NO_ANSWER])
    return rows
