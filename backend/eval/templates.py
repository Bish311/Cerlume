import math
from dataclasses import dataclass

from app.core.errors import EvalFailure
from app.ingestion.vocab import OTHER
from eval.schemas import MAX_GRADE, AboProduct, QueryRow, QuerySlice

Combo = tuple[str, str, str]
BrandKey = tuple[str, str]
PRICE_ROUND_CENTS = 1000
CENTS_PER_DOLLAR = 100
HYPHEN = "-"


@dataclass(frozen=True)
class Draft:
    text: str
    members: list[AboProduct]


def usable(value: str | None) -> str | None:
    if value is None or not value.strip() or value == OTHER:
        return None
    return value


def spoken(category: str) -> str:
    return category.replace(HYPHEN, " ")


def combo_of(product: AboProduct) -> Combo | None:
    category = usable(product.category)
    colour = usable(product.colour)
    material = usable(product.material)
    if category is None or colour is None or material is None:
        return None
    return category, colour, material


def attribute_text(combo: Combo) -> str:
    category, colour, material = combo
    return f"{colour} {material} {spoken(category)}"


def take(drafts: list[Draft], count: int, label: str) -> list[Draft]:
    if len(drafts) < count:
        raise EvalFailure(f"only {len(drafts)} distinct {label} queries exist, need {count}")
    return drafts[:count]


def take_products(products: list[AboProduct], count: int, label: str) -> list[AboProduct]:
    if len(products) < count:
        raise EvalFailure(f"only {len(products)} products can seed {label} queries, need {count}")
    return products[:count]


def attribute_drafts(products: list[AboProduct], count: int) -> list[Draft]:
    groups: dict[Combo, list[AboProduct]] = {}
    for product in products:
        combo = combo_of(product)
        if combo is not None:
            groups.setdefault(combo, []).append(product)
    drafts: list[Draft] = []
    for combo, members in groups.items():
        drafts.append(Draft(attribute_text(combo), members))
    return take(drafts, count, "attribute")


def brand_drafts(products: list[AboProduct], count: int) -> list[Draft]:
    groups: dict[BrandKey, list[AboProduct]] = {}
    for product in products:
        brand = usable(product.brand)
        category = usable(product.category)
        if brand is not None and category is not None:
            groups.setdefault((brand, category), []).append(product)
    drafts: list[Draft] = []
    for (brand, category), members in groups.items():
        drafts.append(Draft(f"{brand} {spoken(category)}", members))
    return take(drafts, count, "brand")


def graded(members: list[AboProduct]) -> dict[str, int]:
    seeds: dict[str, int] = {}
    for member in members:
        seeds[member.id] = MAX_GRADE
    return seeds


def make_row(
    slice_name: QuerySlice, index: int, text: str, relevant: dict[str, int], **fields: str
) -> QueryRow:
    return QueryRow(
        id=f"{slice_name}-{index:03d}",
        slice=slice_name,
        split="dev",
        query=text,
        relevant=relevant,
        **fields,
    )


def draft_rows(slice_name: QuerySlice, drafts: list[Draft]) -> list[QueryRow]:
    rows: list[QueryRow] = []
    for index, draft in enumerate(drafts):
        rows.append(make_row(slice_name, index, draft.text, graded(draft.members)))
    return rows


def price_limit_cents(price_cents: int) -> int:
    return math.ceil(price_cents / PRICE_ROUND_CENTS) * PRICE_ROUND_CENTS


def price_rows(drafts: list[Draft]) -> list[QueryRow]:
    rows: list[QueryRow] = []
    for index, draft in enumerate(drafts):
        limit = price_limit_cents(draft.members[0].price_cents)
        within: list[AboProduct] = []
        for member in draft.members:
            if member.price_cents <= limit:
                within.append(member)
        text = f"{draft.text} under ${limit // CENTS_PER_DOLLAR}"
        rows.append(make_row("price", index, text, graded(within)))
    return rows
