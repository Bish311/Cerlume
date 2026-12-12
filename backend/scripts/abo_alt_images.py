from collections.abc import Iterable

from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger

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
