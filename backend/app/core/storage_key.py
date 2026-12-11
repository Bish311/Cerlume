from pathlib import PurePosixPath

from app.core.errors import InvalidKey

FORBIDDEN_CHARS = ("\\", ":")
PARENT_PART = ".."


def validate_key(key: str) -> str:
    parts = PurePosixPath(key).parts
    for char in FORBIDDEN_CHARS:
        if char in key:
            raise InvalidKey(key)
    if not parts or PARENT_PART in parts or "/".join(parts) != key:
        raise InvalidKey(key)
    return key
