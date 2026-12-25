from pathlib import PurePosixPath

from app.core.errors import InvalidKey

FORBIDDEN_CHARS = ("\\", ":")
PARENT_PART = ".."
IMAGE_SUFFIX = ".webp"
CARD_SUFFIX = "-card.webp"
IMAGE_CACHE_CONTROL = "public, max-age=31536000, immutable"


def card_name(name: str) -> str:
    if not name.endswith(IMAGE_SUFFIX):
        return name
    return name.removesuffix(IMAGE_SUFFIX) + CARD_SUFFIX


def is_card(name: str) -> bool:
    return name.endswith(CARD_SUFFIX)


def validate_key(key: str) -> str:
    parts = PurePosixPath(key).parts
    for char in FORBIDDEN_CHARS:
        if char in key:
            raise InvalidKey(key)
    if not parts or PARENT_PART in parts or "/".join(parts) != key:
        raise InvalidKey(key)
    return key
