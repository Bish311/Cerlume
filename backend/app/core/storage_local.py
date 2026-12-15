import asyncio
from datetime import datetime
from pathlib import Path

from app.core.errors import InvalidKey, NotFound, StorageFailure
from app.core.storage_key import validate_key


class LocalDiskStorage:
    def __init__(self, root: Path, base_url: str) -> None:
        self._root = root.resolve()
        self._base_url = base_url.rstrip("/")

    async def open(self) -> None:
        self._root.mkdir(parents=True, exist_ok=True)

    async def aclose(self) -> None:
        return None

    def _path(self, key: str) -> Path:
        path = (self._root / validate_key(key)).resolve()
        if path == self._root or not path.is_relative_to(self._root):
            raise InvalidKey(key)
        return path

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        path = self._path(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(path.write_bytes, data)
        except OSError as error:
            raise StorageFailure(key) from error
        return f"{self._base_url}/{key}"

    async def get(self, key: str) -> bytes:
        path = self._path(key)
        if not path.is_file():
            raise NotFound(key)
        try:
            return await asyncio.to_thread(path.read_bytes)
        except FileNotFoundError as error:
            raise NotFound(key) from error
        except OSError as error:
            raise StorageFailure(key) from error

    async def delete(self, key: str) -> None:
        path = self._path(key)
        try:
            if path.is_file():
                path.unlink(missing_ok=True)
        except OSError as error:
            raise StorageFailure(key) from error

    async def list_keys(self, prefix: str, before: datetime) -> list[str]:
        try:
            return await asyncio.to_thread(self._scan, prefix, before)
        except OSError as error:
            raise StorageFailure(prefix) from error

    def _scan(self, prefix: str, before: datetime) -> list[str]:
        keys: list[str] = []
        for path in self._root.rglob("*"):
            key = path.relative_to(self._root).as_posix()
            if (
                path.is_file()
                and key.startswith(prefix)
                and path.stat().st_mtime < before.timestamp()
            ):
                keys.append(key)
        return sorted(keys)
