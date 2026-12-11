import asyncio
from collections.abc import Awaitable, Mapping
from contextlib import AsyncExitStack
from importlib import import_module
from typing import Any, Protocol, cast

from app.core.config import Settings
from app.core.errors import NotFound, StorageFailure
from app.core.storage_key import validate_key

REGION = "auto"
MISSING_CODES = frozenset({"NoSuchKey", "404"})
S3_ERROR: type[Exception] = import_module("botocore.exceptions").ClientError
BOTO_ERROR: type[Exception] = import_module("botocore.exceptions").BotoCoreError


class S3Body(Protocol):
    def read(self) -> Awaitable[bytes]: ...


class S3Client(Protocol):
    def put_object(
        self, *, Bucket: str, Key: str, Body: bytes, ContentType: str
    ) -> Awaitable[object]: ...

    def get_object(self, *, Bucket: str, Key: str) -> Awaitable[Mapping[str, Any]]: ...

    def delete_object(self, *, Bucket: str, Key: str) -> Awaitable[object]: ...

    def list_objects_v2(self, **params: str) -> Awaitable[Mapping[str, Any]]: ...


async def open_client(settings: Settings, stack: AsyncExitStack) -> S3Client:
    session = import_module("aioboto3").Session()
    manager = session.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name=REGION,
    )
    return cast(S3Client, await stack.enter_async_context(manager))


class R2Storage:
    def __init__(self, settings: Settings, client: S3Client | None = None) -> None:
        self._settings = settings
        self._client = client
        self._stack = AsyncExitStack()
        self._lock = asyncio.Lock()
        self._bucket = settings.r2_bucket
        self._base_url = settings.public_image_base_url.rstrip("/")

    async def open(self) -> None:
        await self._s3()

    async def aclose(self) -> None:
        await self._stack.aclose()

    async def _s3(self) -> S3Client:
        async with self._lock:
            if self._client is None:
                self._client = await open_client(self._settings, self._stack)
            return self._client

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        client = await self._s3()
        await client.put_object(
            Bucket=self._bucket, Key=validate_key(key), Body=data, ContentType=content_type
        )
        return f"{self._base_url}/{key}"

    async def get(self, key: str) -> bytes:
        client = await self._s3()
        try:
            response = await client.get_object(Bucket=self._bucket, Key=validate_key(key))
        except S3_ERROR as error:
            details = getattr(error, "response", {}).get("Error", {})
            if details.get("Code") in MISSING_CODES:
                raise NotFound(key) from error
            raise
        return await response["Body"].read()

    async def delete(self, key: str) -> None:
        client = await self._s3()
        try:
            await client.delete_object(Bucket=self._bucket, Key=validate_key(key))
        except (S3_ERROR, BOTO_ERROR) as error:
            raise StorageFailure(key) from error

    async def list_keys(self, prefix: str) -> list[str]:
        client = await self._s3()
        keys: list[str] = []
        params = {"Bucket": self._bucket, "Prefix": prefix}
        while True:
            page = await client.list_objects_v2(**params)
            for item in page.get("Contents", []):
                keys.append(item["Key"])
            if not page.get("IsTruncated"):
                return sorted(keys)
            params["ContinuationToken"] = page["NextContinuationToken"]
