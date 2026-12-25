from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from botocore.exceptions import ClientError
from httpx import ASGITransport, AsyncClient
from types_aiobotocore_s3 import S3Client

from app.core.config import Settings
from app.core.errors import InvalidKey, NotFound, StorageFailure
from app.core.storage import LocalDiskStorage, R2Storage, build_storage
from app.main import create_app
from tests.storage_support import all_keys

BASE_URL = "http://localhost:8000/images"
BUCKET = "bish1-bucket"
PAYLOAD = b"bish1-image-bytes"
WEBP = "image/webp"
OK_STATUS = 200
ONE_MINUTE = timedelta(minutes=1)
FOREVER = "public, max-age=31536000, immutable"


def build_local(tmp_path: Path) -> LocalDiskStorage:
    return LocalDiskStorage(tmp_path, BASE_URL)


class FakeBody:
    def __init__(self, data: bytes) -> None:
        self.data = data

    async def read(self) -> bytes:
        return self.data


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.modified: dict[str, datetime] = {}
        self.page_size = 2
        self.cache_control: dict[str, str] = {}

    async def put_object(
        self, *, Bucket: str, Key: str, Body: bytes, ContentType: str, CacheControl: str
    ) -> object:
        assert Bucket == BUCKET
        assert ContentType == WEBP
        self.cache_control[Key] = CacheControl
        self.objects[Key] = Body
        self.modified[Key] = datetime.now(UTC)
        return {}

    async def get_object(self, *, Bucket: str, Key: str) -> Mapping[str, Any]:
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey", "Message": Key}}, "GetObject")
        return {"Body": FakeBody(self.objects[Key])}

    async def delete_object(self, *, Bucket: str, Key: str) -> object:
        self.objects.pop(Key, None)
        return {}

    async def list_objects_v2(self, **params: str) -> Mapping[str, Any]:
        keys: list[str] = []
        for key in sorted(self.objects):
            if key.startswith(params["Prefix"]):
                keys.append(key)
        start = int(params.get("ContinuationToken", "0"))
        page = keys[start : start + self.page_size]
        contents: list[dict[str, Any]] = []
        for key in page:
            contents.append({"Key": key, "LastModified": self.modified[key]})
        more = start + self.page_size < len(keys)
        return {
            "Contents": contents,
            "IsTruncated": more,
            "NextContinuationToken": str(start + self.page_size),
        }


class ForbiddenS3(FakeS3):
    async def get_object(self, *, Bucket: str, Key: str) -> Mapping[str, Any]:
        raise ClientError({"Error": {"Code": "AccessDenied", "Message": Key}}, "GetObject")


class FailingDeleteS3(FakeS3):
    async def delete_object(self, *, Bucket: str, Key: str) -> object:
        raise ClientError({"Error": {"Code": "InternalError", "Message": Key}}, "DeleteObject")


def build_r2(settings: Settings, client: FakeS3) -> R2Storage:
    configured = settings.model_copy(update={"r2_bucket": BUCKET})
    return R2Storage(configured, cast(S3Client, client))


async def test_local_put_get_round_trip(tmp_path: Path) -> None:
    storage = build_local(tmp_path)
    url = await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    assert url == f"{BASE_URL}/catalog/a.webp"
    assert await storage.get("catalog/a.webp") == PAYLOAD


async def test_local_get_missing_raises_not_found(tmp_path: Path) -> None:
    with pytest.raises(NotFound):
        await build_local(tmp_path).get("catalog/missing.webp")


async def test_local_list_keys_sorted(tmp_path: Path) -> None:
    storage = build_local(tmp_path)
    await storage.put("catalog/b.webp", PAYLOAD, WEBP)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    await storage.put("uploads/c.webp", PAYLOAD, WEBP)
    assert await all_keys(storage, "catalog/") == ["catalog/a.webp", "catalog/b.webp"]


async def test_local_list_keys_skips_keys_newer_than_before(tmp_path: Path) -> None:
    storage = build_local(tmp_path)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    assert await storage.list_keys("catalog/", datetime.now(UTC) - ONE_MINUTE) == []
    assert await storage.list_keys("catalog/", datetime.now(UTC) + ONE_MINUTE) == ["catalog/a.webp"]


async def test_local_delete_removes_file(tmp_path: Path) -> None:
    storage = build_local(tmp_path)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    await storage.delete("catalog/a.webp")
    with pytest.raises(NotFound):
        await storage.get("catalog/a.webp")


async def test_local_delete_missing_is_silent(tmp_path: Path) -> None:
    await build_local(tmp_path).delete("catalog/missing.webp")


async def test_local_put_into_a_blocked_directory_is_storage_failure(tmp_path: Path) -> None:
    (tmp_path / "catalog").write_text("a file where a directory should be", encoding="utf-8")
    with pytest.raises(StorageFailure):
        await build_local(tmp_path).put("catalog/a.webp", PAYLOAD, WEBP)


async def test_local_put_write_error_is_storage_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(self: Path, data: bytes) -> int:
        raise PermissionError("bish1 disk is read-only")

    monkeypatch.setattr(Path, "write_bytes", refuse)
    with pytest.raises(StorageFailure):
        await build_local(tmp_path).put("catalog/a.webp", PAYLOAD, WEBP)


async def test_local_get_read_error_is_storage_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    storage = build_local(tmp_path)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)

    def refuse(self: Path) -> bytes:
        raise PermissionError("bish1 file is locked")

    monkeypatch.setattr(Path, "read_bytes", refuse)
    with pytest.raises(StorageFailure):
        await storage.get("catalog/a.webp")


async def test_local_list_keys_scan_error_is_storage_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(self: Path, pattern: str) -> list[Path]:
        raise PermissionError("bish1 directory is unreadable")

    monkeypatch.setattr(Path, "rglob", refuse)
    with pytest.raises(StorageFailure):
        await all_keys(build_local(tmp_path), "catalog/")


BAD_KEYS = [
    "",
    ".",
    "../escape.webp",
    "catalog/../../escape.webp",
    "catalog/../uploads/a.webp",
    "/abs.webp",
    "//server/share/a.webp",
    "\\\\server\\share\\a.webp",
    "catalog\\a.webp",
    "C:walnut-table.webp",
    "C:/walnut-table.webp",
    "./a.webp",
    "catalog//a.webp",
    "catalog/",
]


@pytest.mark.parametrize("key", BAD_KEYS)
async def test_rejects_non_canonical_keys(settings: Settings, tmp_path: Path, key: str) -> None:
    drivers: list[LocalDiskStorage | R2Storage] = [
        LocalDiskStorage(tmp_path / "root", BASE_URL),
        build_r2(settings, FakeS3()),
    ]
    for storage in drivers:
        with pytest.raises(InvalidKey):
            await storage.put(key, PAYLOAD, WEBP)
        with pytest.raises(InvalidKey):
            await storage.get(key)
        with pytest.raises(InvalidKey):
            await storage.delete(key)


async def test_local_delete_survives_a_concurrent_delete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    storage = build_local(tmp_path)

    def still_looks_present(_: Path) -> bool:
        return True

    monkeypatch.setattr(Path, "is_file", still_looks_present)
    await storage.delete("catalog/gone.webp")


async def test_local_delete_directory_is_a_no_op(tmp_path: Path) -> None:
    storage = build_local(tmp_path)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    await storage.delete("catalog")
    assert await storage.get("catalog/a.webp") == PAYLOAD


async def test_local_files_are_served_under_images(settings: Settings) -> None:
    storage = build_storage(settings)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    app = create_app(settings)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/images/catalog/a.webp")
    assert response.status_code == OK_STATUS
    assert response.content == PAYLOAD
    assert response.headers["content-type"] == WEBP
    assert response.headers["cache-control"] == FOREVER


async def test_local_mount_creates_missing_directory(settings: Settings, tmp_path: Path) -> None:
    missing = tmp_path / "fresh"
    create_app(settings.model_copy(update={"local_storage_dir": missing}))
    assert missing.is_dir()


async def test_r2_driver_has_no_images_mount(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"storage_driver": "r2"}))
    paths: list[str] = []
    for route in app.routes:
        paths.append(getattr(route, "path", ""))
    assert "/images" not in paths


def test_build_storage_dispatches_on_driver(settings: Settings) -> None:
    assert isinstance(build_storage(settings), LocalDiskStorage)
    r2 = settings.model_copy(update={"storage_driver": "r2"})
    assert isinstance(build_storage(r2), R2Storage)


async def test_r2_put_returns_public_url(settings: Settings) -> None:
    client = FakeS3()
    url = await build_r2(settings, client).put("catalog/a.webp", PAYLOAD, WEBP)
    assert url == f"{BASE_URL}/catalog/a.webp"
    assert client.objects == {"catalog/a.webp": PAYLOAD}
    assert client.cache_control == {"catalog/a.webp": FOREVER}


async def test_r2_get_round_trip(settings: Settings) -> None:
    storage = build_r2(settings, FakeS3())
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    assert await storage.get("catalog/a.webp") == PAYLOAD


async def test_r2_missing_key_raises_not_found(settings: Settings) -> None:
    with pytest.raises(NotFound):
        await build_r2(settings, FakeS3()).get("catalog/missing.webp")


async def test_r2_other_client_errors_propagate(settings: Settings) -> None:
    with pytest.raises(ClientError):
        await build_r2(settings, ForbiddenS3()).get("catalog/a.webp")


async def test_r2_list_keys_follows_pages(settings: Settings) -> None:
    client = FakeS3()
    storage = build_r2(settings, client)
    for name in ("c", "a", "b"):
        await storage.put(f"catalog/{name}.webp", PAYLOAD, WEBP)
    await storage.put("uploads/z.webp", PAYLOAD, WEBP)
    expected = ["catalog/a.webp", "catalog/b.webp", "catalog/c.webp"]
    assert await all_keys(storage, "catalog/") == expected


async def test_r2_list_keys_skips_keys_newer_than_before(settings: Settings) -> None:
    client = FakeS3()
    storage = build_r2(settings, client)
    await storage.put("catalog/old.webp", PAYLOAD, WEBP)
    await storage.put("catalog/new.webp", PAYLOAD, WEBP)
    client.modified["catalog/old.webp"] = datetime.now(UTC) - ONE_MINUTE - ONE_MINUTE
    cutoff = datetime.now(UTC) - ONE_MINUTE
    assert await storage.list_keys("catalog/", cutoff) == ["catalog/old.webp"]


async def test_r2_delete_failure_is_storage_failure(settings: Settings) -> None:
    storage = build_r2(settings, FailingDeleteS3())
    with pytest.raises(StorageFailure):
        await storage.delete("catalog/a.webp")


async def test_local_delete_failure_is_storage_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    storage = build_local(tmp_path)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)

    def refuse(_: Path, missing_ok: bool = False) -> None:
        raise PermissionError("bish1 locked")

    monkeypatch.setattr(Path, "unlink", refuse)
    with pytest.raises(StorageFailure):
        await storage.delete("catalog/a.webp")


async def test_r2_delete_removes_object(settings: Settings) -> None:
    client = FakeS3()
    storage = build_r2(settings, client)
    await storage.put("catalog/a.webp", PAYLOAD, WEBP)
    await storage.delete("catalog/a.webp")
    assert client.objects == {}
