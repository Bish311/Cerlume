import csv
import gzip
import io
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse
from uuid import uuid4

import httpx

from app.core.errors import NotFound, StorageFailure
from app.core.logging import get_logger

ABO_BASE_URL = "https://amazon-berkeley-objects.s3.amazonaws.com/"
LISTING_SHARDS = "0123456789abcdef"
LISTING_URL = ABO_BASE_URL + "listings/metadata/listings_{shard}.json.gz"
IMAGES_INDEX_URL = ABO_BASE_URL + "images/metadata/images.csv.gz"
IMAGE_VARIANT = "original"
DOWNLOAD_TIMEOUT_S = 120.0
TEXT_ENCODING = "utf-8"
PARTIAL_SUFFIX = ".part"

logger = get_logger(__name__)


class Downloader(Protocol):
    def fetch(self, url: str) -> bytes: ...


class HttpDownloader:
    def __init__(self, cache_dir: Path, transport: httpx.BaseTransport | None = None) -> None:
        self._cache_dir = cache_dir.resolve()
        self._client = httpx.Client(transport=transport, timeout=DOWNLOAD_TIMEOUT_S)

    def __enter__(self) -> "HttpDownloader":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def fetch(self, url: str) -> bytes:
        target = (self._cache_dir / urlparse(url).path.lstrip("/")).resolve()
        if not target.is_relative_to(self._cache_dir):
            raise StorageFailure(f"refusing to cache {url} outside the cache directory")
        if target.is_file():
            return target.read_bytes()
        try:
            response = self._client.get(url)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise StorageFailure(f"could not download {url}: {error}") from error
        store(target, response.content)
        logger.info("downloaded %s", url)
        return response.content


def store(target: Path, content: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{target.name}.{uuid4().hex}{PARTIAL_SUFFIX}")
    partial.write_bytes(content)
    try:
        partial.replace(target)
    except OSError as error:
        partial.unlink(missing_ok=True)
        if not target.is_file():
            raise StorageFailure(f"could not store {target}: {error}") from error


def listings_lines(downloader: Downloader) -> Iterable[str]:
    for shard in LISTING_SHARDS:
        data = downloader.fetch(LISTING_URL.format(shard=shard))
        with gzip.open(io.BytesIO(data), "rt", encoding=TEXT_ENCODING) as handle:
            for line in handle:
                if line.strip():
                    yield line.strip()


def images_index(downloader: Downloader) -> dict[str, str]:
    data = gzip.decompress(downloader.fetch(IMAGES_INDEX_URL))
    index: dict[str, str] = {}
    for row in csv.DictReader(io.StringIO(data.decode(TEXT_ENCODING))):
        index[row["image_id"]] = row["path"]
    return index


def image_url(images_csv: dict[str, str], image_id: str) -> str:
    path = images_csv.get(image_id)
    if path is None:
        raise NotFound(f"image {image_id} is not in the abo image index")
    return f"{ABO_BASE_URL}images/{IMAGE_VARIANT}/{path}"
