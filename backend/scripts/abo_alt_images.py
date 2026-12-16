from collections.abc import Iterable
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger
from scripts.abo_known import english
from scripts.abo_listings import TARGET_PRODUCT_TYPES, Listing
from scripts.abo_quota_table import WIDER_PRODUCT_TYPES
from scripts.abo_select import spread_key

IN_CATALOGUE_TYPES = TARGET_PRODUCT_TYPES + WIDER_PRODUCT_TYPES

logger = get_logger(__name__)


class AltListing(BaseModel):
    item_id: str
    main_image_id: str | None = None
    other_image_id: list[str] | None = None


def alt_image_ids(lines: Iterable[str], wanted: set[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for line in lines:
        try:
            listing = AltListing.model_validate_json(line)
        except ValidationError:
            logger.debug("skipping unreadable listing line")
            continue
        if listing.item_id not in wanted or listing.item_id in found:
            continue
        alternatives: list[str] = []
        for image_id in listing.other_image_id or []:
            if image_id != listing.main_image_id and image_id not in alternatives:
                alternatives.append(image_id)
        found[listing.item_id] = alternatives
        if len(found) == len(wanted):
            break
    return found


@dataclass(frozen=True)
class OffCatalogImage:
    item_id: str
    image_id: str
    title: str


def offcatalog_candidate(line: str, index: dict[str, str]) -> OffCatalogImage | None:
    try:
        listing = Listing.model_validate_json(line)
    except ValidationError:
        return None
    kind = listing.product_type[0].value if listing.product_type else ""
    title = english(listing.item_name)
    image = listing.main_image_id
    if not kind or kind in IN_CATALOGUE_TYPES or title is None or image not in index:
        return None
    return OffCatalogImage(listing.item_id, image, title)


def offcatalog_images(
    lines: Iterable[str], index: dict[str, str], count: int
) -> list[OffCatalogImage]:
    found: dict[str, OffCatalogImage] = {}
    for line in lines:
        candidate = offcatalog_candidate(line, index)
        if candidate is not None:
            found.setdefault(candidate.item_id, candidate)
    ordered = sorted(found.values(), key=item_order)
    return ordered[:count]


def item_order(image: OffCatalogImage) -> str:
    return spread_key(image.item_id)
