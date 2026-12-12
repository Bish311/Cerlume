from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256
from operator import attrgetter

from pydantic import BaseModel, ValidationError

from app.catalog.schemas import MAX_TITLE_CHARS
from app.core.logging import get_logger
from app.ingestion.schemas import MAX_KNOWN_VALUE_CHARS

TARGET_PRODUCT_TYPES = (
    "CHAIR",
    "SOFA",
    "TABLE",
    "LAMP",
    "RUG",
    "SHELF",
    "BED",
    "DESK",
    "OTTOMAN",
    "HOME_MIRROR",
)
PRICE_MIN_CENTS = 1500
PRICE_MAX_CENTS = 49900
STOCK_MAX = 40
PRICE_STEP_CENTS = 100
PRICE_ENDING_CENTS = 99
SEED_HEX_DIGITS = 16
ENGLISH_PREFIX = "en_"
KNOWN_FIELDS = (("colour", "color"), ("material", "material"), ("style", "style"))
FIRST_STEP = (PRICE_MIN_CENTS - PRICE_ENDING_CENTS + PRICE_STEP_CENTS - 1) // PRICE_STEP_CENTS
LAST_STEP = (PRICE_MAX_CENTS - PRICE_ENDING_CENTS) // PRICE_STEP_CENTS
PRICE_SLOTS = LAST_STEP - FIRST_STEP + 1

logger = get_logger(__name__)


class Tagged(BaseModel):
    language_tag: str = ""
    value: str = ""


class Listing(BaseModel):
    item_id: str
    item_name: list[Tagged] | None = None
    brand: list[Tagged] | None = None
    color: list[Tagged] | None = None
    material: list[Tagged] | None = None
    style: list[Tagged] | None = None
    product_type: list[Tagged] | None = None
    main_image_id: str | None = None


@dataclass(frozen=True)
class AboItem:
    item_id: str
    title: str
    brand: str | None
    product_type: str
    main_image_id: str
    known: dict[str, str]


def english(values: list[Tagged] | None) -> str | None:
    for entry in values or []:
        text = entry.value.strip()
        if entry.language_tag.startswith(ENGLISH_PREFIX) and text:
            return text
    return None


def parse_listing(line: str) -> AboItem | None:
    try:
        listing = Listing.model_validate_json(line)
    except ValidationError:
        logger.debug("skipping unreadable listing line")
        return None
    title = english(listing.item_name)
    kind = listing.product_type[0].value if listing.product_type else ""
    if title is None or not listing.main_image_id or kind not in TARGET_PRODUCT_TYPES:
        return None
    known: dict[str, str] = {}
    for key, source in KNOWN_FIELDS:
        value = english(getattr(listing, source))
        if value is not None:
            known[key] = value[:MAX_KNOWN_VALUE_CHARS].rstrip()
    clipped = title[:MAX_TITLE_CHARS].rstrip()
    brand = english(listing.brand)
    return AboItem(listing.item_id, clipped, brand, kind, listing.main_image_id, known)


def select_items(lines: Iterable[str], limit: int) -> list[AboItem]:
    seen: dict[str, AboItem] = {}
    for line in lines:
        item = parse_listing(line)
        if item is not None and item.item_id not in seen:
            seen[item.item_id] = item
    by_type: dict[str, list[AboItem]] = {}
    for item in sorted(seen.values(), key=attrgetter("item_id")):
        by_type.setdefault(item.product_type, []).append(item)
    chosen: list[AboItem] = []
    depth = len(seen)
    for rank in range(depth):
        for product_type in TARGET_PRODUCT_TYPES:
            group = by_type.get(product_type, [])
            if rank < len(group) and len(chosen) < limit:
                chosen.append(group[rank])
    return chosen


def price_and_stock(item_id: str) -> tuple[int, int]:
    seed = int(sha256(item_id.encode()).hexdigest()[:SEED_HEX_DIGITS], 16)
    step = FIRST_STEP + seed % PRICE_SLOTS
    price = step * PRICE_STEP_CENTS + PRICE_ENDING_CENTS
    stock = seed // PRICE_SLOTS % (STOCK_MAX + 1)
    return price, stock
