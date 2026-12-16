from collections.abc import Iterable
from hashlib import sha256

from scripts.abo_listings import TARGET_PRODUCT_TYPES, AboItem, parse_listing

PRICE_MIN_CENTS = 1500
PRICE_MAX_CENTS = 49900
STOCK_MAX = 40
PRICE_STEP_CENTS = 100
PRICE_ENDING_CENTS = 99
SEED_HEX_DIGITS = 16
DEFAULT_BAND = (PRICE_MIN_CENTS, PRICE_MAX_CENTS)


def spread_key(item_id: str) -> str:
    return sha256(item_id.encode()).hexdigest()


def item_key(item: AboItem) -> str:
    return spread_key(item.item_id)


def group_by_type(
    lines: Iterable[str], allowed: tuple[str, ...] = TARGET_PRODUCT_TYPES
) -> dict[str, list[AboItem]]:
    seen: dict[str, AboItem] = {}
    for line in lines:
        item = parse_listing(line, allowed)
        if item is not None and item.item_id not in seen:
            seen[item.item_id] = item
    groups: dict[str, list[AboItem]] = {}
    for item in sorted(seen.values(), key=item_key):
        groups.setdefault(item.product_type, []).append(item)
    return groups


def next_fresh(group: list[AboItem], cursor: int, images: set[str]) -> tuple[AboItem | None, int]:
    while cursor < len(group):
        item = group[cursor]
        cursor += 1
        if item.main_image_id not in images:
            return item, cursor
    return None, cursor


def select_items(lines: Iterable[str], limit: int) -> list[AboItem]:
    groups = group_by_type(lines)
    cursors = dict.fromkeys(TARGET_PRODUCT_TYPES, 0)
    images: set[str] = set()
    chosen: list[AboItem] = []
    progressed = True
    while progressed and len(chosen) < limit:
        progressed = False
        for kind in TARGET_PRODUCT_TYPES:
            if len(chosen) >= limit:
                break
            item, cursors[kind] = next_fresh(groups.get(kind, []), cursors[kind], images)
            if item is not None:
                chosen.append(item)
                images.add(item.main_image_id)
                progressed = True
    return chosen


def price_and_stock(item_id: str, band: tuple[int, int] = DEFAULT_BAND) -> tuple[int, int]:
    low, high = band
    first_step = (low - PRICE_ENDING_CENTS + PRICE_STEP_CENTS - 1) // PRICE_STEP_CENTS
    slots = (high - PRICE_ENDING_CENTS) // PRICE_STEP_CENTS - first_step + 1
    seed = int(spread_key(item_id)[:SEED_HEX_DIGITS], 16)
    price = (first_step + seed % slots) * PRICE_STEP_CENTS + PRICE_ENDING_CENTS
    stock = seed // slots % (STOCK_MAX + 1)
    return price, stock
