from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.catalog.schemas import MAX_TITLE_CHARS
from app.core.logging import get_logger
from scripts.abo_known import Tagged, english, known_values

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

logger = get_logger(__name__)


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


def parse_listing(line: str, allowed: tuple[str, ...] = TARGET_PRODUCT_TYPES) -> AboItem | None:
    try:
        listing = Listing.model_validate_json(line)
    except ValidationError:
        logger.debug("skipping unreadable listing line")
        return None
    title = english(listing.item_name)
    kind = listing.product_type[0].value if listing.product_type else ""
    if title is None or not listing.main_image_id or kind not in allowed:
        return None
    known = known_values(kind, listing.color, listing.material, listing.style)
    clipped = title[:MAX_TITLE_CHARS].rstrip()
    brand = english(listing.brand)
    return AboItem(listing.item_id, clipped, brand, kind, listing.main_image_id, known)
