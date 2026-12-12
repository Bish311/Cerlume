import random

from eval.image_rows import image_rows, image_text_rows
from eval.no_answer import no_answer_rows
from eval.schemas import EVAL_SEED, AboProduct, QueryRow, QuerySlice
from eval.templates import (
    Combo,
    attribute_drafts,
    brand_drafts,
    draft_rows,
    price_rows,
)

SLICE_WEIGHTS: dict[QuerySlice, int] = {
    "exact_brand": 15,
    "attribute": 20,
    "paraphrase": 15,
    "price": 15,
    "image": 15,
    "image_text": 10,
    "no_answer": 10,
}
WEIGHT_TOTAL = 100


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


def plan_queries(
    products: list[AboProduct],
    existing: set[Combo],
    alt_ids: dict[str, list[str]],
    total: int,
    seed: int = EVAL_SEED,
) -> list[QueryRow]:
    counts = slice_counts(total)
    pool = shuffled(products, seed)
    wanted = counts["attribute"] + counts["paraphrase"] + counts["price"]
    attribute = attribute_drafts(pool, wanted)
    first = counts["attribute"]
    second = first + counts["paraphrase"]
    rows = draft_rows("exact_brand", brand_drafts(pool, counts["exact_brand"]))
    rows += draft_rows("attribute", attribute[:first])
    rows += draft_rows("paraphrase", attribute[first:second])
    rows += price_rows(attribute[second:])
    rows += image_rows(pool, alt_ids, counts["image"], seed)
    rows += image_text_rows(pool[::-1], alt_ids, counts["image_text"], seed)
    rows += no_answer_rows(existing, counts["no_answer"], seed)
    return rows
