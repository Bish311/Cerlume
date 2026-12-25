from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from datetime import datetime
from importlib import import_module
from typing import TYPE_CHECKING

from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.errors import NotFound, StorageFailure
from app.core.storage_key import IMAGE_CACHE_CONTROL, validate_key

if TYPE_CHECKING:
    from types_aiobotocore_s3 import S3Client

REGION = "auto"
MISSING_CODES = frozenset({"NoSuchKey", "404"})


async def open_client(settings: Settings, stack: AsyncExitStack) -> S3Client:
    session = import_module("aioboto3").Session()
    manager = session.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name=REGION,
    )
    return await stack.enter_async_context(manager)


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
            Bucket=self._bucket,
            Key=validate_key(key),
            Body=data,
            ContentType=content_type,
            CacheControl=IMAGE_CACHE_CONTROL,
        )
        return f"{self._base_url}/{key}"

    async def get(self, key: str) -> bytes:
        client = await self._s3()
        try:
            response = await client.get_object(Bucket=self._bucket, Key=validate_key(key))
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in MISSING_CODES:
                raise NotFound(key) from error
            raise
        return await response["Body"].read()

    async def delete(self, key: str) -> None:
        client = await self._s3()
        try:
            await client.delete_object(Bucket=self._bucket, Key=validate_key(key))
        except (ClientError, BotoCoreError) as error:
            raise StorageFailure(key) from error

    async def list_keys(self, prefix: str, before: datetime) -> list[str]:
        client = await self._s3()
        keys: list[str] = []
        token = ""
        while True:
            if token:
                page = await client.list_objects_v2(
                    Bucket=self._bucket, Prefix=prefix, ContinuationToken=token
                )
            else:
                page = await client.list_objects_v2(Bucket=self._bucket, Prefix=prefix)
            for item in page.get("Contents", []):
                modified = item.get("LastModified")
                if modified is not None and modified < before:
                    keys.append(item.get("Key", ""))
            if not page.get("IsTruncated"):
                return sorted(keys)
            token = page["NextContinuationToken"]
