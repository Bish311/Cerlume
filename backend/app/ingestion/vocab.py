import re
from typing import Literal

OTHER = "other"
SEPARATORS = re.compile(r"[\s_]+")

CATEGORY = (
    "sofa",
    "armchair",
    "side-table",
    "coffee-table",
    "dining-table",
    "dining-chair",
    "stool",
    "bench",
    "rug",
    "lamp",
    "bed",
    "mattress",
    "shelf",
    "bookcase",
    "desk",
    "office-chair",
    "cabinet",
    "dresser",
    "tv-stand",
    "mirror",
    "curtain",
    "cushion",
    "vase",
    "planter",
    "shoes",
    "boots",
    "sandals",
    "handbag",
    "hat",
    "backpack",
    "wallet",
    "stationery",
    "pen",
    "notebook",
    "tent",
    "sleeping-bag",
    "camping-gear",
    "cookware",
    "kitchen-tool",
    "knife",
    "cup",
    "phone-case",
    "headphones",
    "speaker",
    "keyboard",
    "mouse",
    "computer-accessory",
    "tripod",
    "toy",
    "puzzle",
    OTHER,
)
COLOUR = (
    "black",
    "white",
    "grey",
    "beige",
    "brown",
    "tan",
    "cream",
    "red",
    "orange",
    "yellow",
    "green",
    "blue",
    "navy",
    "purple",
    "pink",
    "gold",
    "silver",
    "multicolour",
    "clear",
    OTHER,
)
MATERIAL = (
    "wood",
    "metal",
    "fabric",
    "leather",
    "velvet",
    "glass",
    "marble",
    "plastic",
    "rattan",
    "wicker",
    "bamboo",
    "ceramic",
    "stone",
    "wool",
    "cotton",
    "linen",
    "faux-leather",
    "foam",
    "nylon",
    "canvas",
    "rubber",
    "paper",
    "silicone",
    OTHER,
)
STYLE = (
    "modern",
    "contemporary",
    "mid-century",
    "scandinavian",
    "industrial",
    "rustic",
    "traditional",
    "farmhouse",
    "bohemian",
    "minimalist",
    "coastal",
    "vintage",
    "art-deco",
    "glam",
    "transitional",
    "casual",
    "sporty",
    OTHER,
)
SHAPE = (
    "rectangular",
    "square",
    "round",
    "oval",
    "l-shaped",
    "u-shaped",
    "curved",
    "hexagonal",
    "octagonal",
    "triangular",
    "cylindrical",
    "cube",
    "tapered",
    "irregular",
    OTHER,
)

COLOUR_SYNONYMS = {
    "gray": "grey",
    "ivory": "cream",
    "multi": "multicolour",
    "multi-colored": "multicolour",
}

MATERIAL_SYNONYMS = {"stainless-steel": "metal"}

SYNONYMS = {"colour": COLOUR_SYNONYMS, "material": MATERIAL_SYNONYMS}

VocabField = Literal["category", "colour", "material", "style", "shape"]

VOCAB: dict[VocabField, tuple[str, ...]] = {
    "category": CATEGORY,
    "colour": COLOUR,
    "material": MATERIAL,
    "style": STYLE,
    "shape": SHAPE,
}


def map_to_vocab(field: VocabField, value: str | None) -> str:
    if value is None:
        return OTHER
    cleaned = SEPARATORS.sub("-", value.strip().lower())
    cleaned = SYNONYMS.get(field, {}).get(cleaned, cleaned)
    if cleaned in VOCAB[field]:
        return cleaned
    return OTHER
