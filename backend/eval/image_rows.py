import random

from eval.schemas import SLICE_IMAGE, SLICE_IMAGE_TEXT, AboProduct, QueryRow
from eval.templates import attribute_text, combo_of, graded, make_row, take_products


def pick_alt(alt_ids: dict[str, list[str]], product: AboProduct, rng: random.Random) -> str:
    return rng.choice(alt_ids[product.source_id])


def with_alt(products: list[AboProduct], alt_ids: dict[str, list[str]]) -> list[AboProduct]:
    eligible: list[AboProduct] = []
    for product in products:
        if alt_ids.get(product.source_id):
            eligible.append(product)
    return eligible


def image_rows(
    products: list[AboProduct], alt_ids: dict[str, list[str]], count: int, seed: int
) -> list[QueryRow]:
    rng = random.Random(seed)
    rows: list[QueryRow] = []
    for index, product in enumerate(take_products(with_alt(products, alt_ids), count, SLICE_IMAGE)):
        rows.append(
            make_row(
                SLICE_IMAGE,
                index,
                product.title,
                graded([product]),
                image_product_id=product.id,
                image_id=pick_alt(alt_ids, product, rng),
            )
        )
    return rows


def image_text_rows(
    products: list[AboProduct], alt_ids: dict[str, list[str]], count: int, seed: int
) -> list[QueryRow]:
    rng = random.Random(seed)
    with_combo: list[AboProduct] = []
    for product in with_alt(products, alt_ids):
        if combo_of(product) is not None:
            with_combo.append(product)
    rows: list[QueryRow] = []
    for index, product in enumerate(take_products(with_combo, count, SLICE_IMAGE_TEXT)):
        combo = combo_of(product)
        if combo is None:
            continue
        rows.append(
            make_row(
                SLICE_IMAGE_TEXT,
                index,
                attribute_text(combo),
                graded([product]),
                image_product_id=product.id,
                image_id=pick_alt(alt_ids, product, rng),
            )
        )
    return rows
