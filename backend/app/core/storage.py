from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from app.core.config import Settings
from app.core.storage_local import LocalDiskStorage
from app.core.storage_r2 import R2Storage


class Storage(Protocol):
    async def open(self) -> None: ...

    async def aclose(self) -> None: ...

    async def put(self, key: str, data: bytes, content_type: str) -> str: ...

    async def get(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...

    async def list_keys(self, prefix: str, before: datetime) -> list[str]: ...


def build_local(settings: Settings) -> Storage:
    return LocalDiskStorage(settings.local_storage_dir, settings.public_image_base_url)


def build_r2(settings: Settings) -> Storage:
    return R2Storage(settings)


_DRIVERS: dict[str, Callable[[Settings], Storage]] = {"local": build_local, "r2": build_r2}


def build_storage(settings: Settings) -> Storage:
    return _DRIVERS[settings.storage_driver](settings)


__all__ = ["LocalDiskStorage", "R2Storage", "Storage", "build_storage"]
