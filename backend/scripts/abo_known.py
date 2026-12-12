from pydantic import BaseModel

from app.ingestion.schemas import MAX_KNOWN_VALUE_CHARS
from app.ingestion.vocab import OTHER, map_to_vocab

ENGLISH_PREFIX = "en_"
PRODUCT_CATEGORY = {
    "SOFA": "sofa",
    "RUG": "rug",
    "LAMP": "lamp",
    "BED": "bed",
    "DESK": "desk",
    "SHELF": "shelf",
    "HOME_MIRROR": "mirror",
}


class Tagged(BaseModel):
    language_tag: str = ""
    value: str = ""
    standardized_values: list[str] | None = None


def english(values: list[Tagged] | None) -> str | None:
    for entry in values or []:
        text = entry.value.strip()
        if entry.language_tag.startswith(ENGLISH_PREFIX) and text:
            return text
    return None


def standard_colour(values: list[Tagged] | None) -> str | None:
    for entry in values or []:
        if not entry.language_tag.startswith(ENGLISH_PREFIX):
            continue
        for text in entry.standardized_values or []:
            if text.strip():
                return text.strip()
    return None


def clip(text: str) -> str:
    return text[:MAX_KNOWN_VALUE_CHARS].rstrip()


def known_values(
    kind: str,
    color: list[Tagged] | None,
    material: list[Tagged] | None,
    style: list[Tagged] | None,
) -> dict[str, str]:
    known: dict[str, str] = {}
    colour = standard_colour(color) or english(color)
    if colour is not None:
        known["colour"] = clip(colour)
    made_of = english(material)
    if made_of is not None:
        known["material"] = clip(made_of)
    look = english(style)
    if look is not None and map_to_vocab("style", look) != OTHER:
        known["style"] = clip(look)
    if kind in PRODUCT_CATEGORY:
        known["category"] = PRODUCT_CATEGORY[kind]
    return known
