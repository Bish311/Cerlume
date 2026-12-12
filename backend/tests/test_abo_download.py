import gzip
from pathlib import Path

import httpx
import pytest

from app.core.errors import NotFound, StorageFailure
from scripts.abo_download import (
    ABO_BASE_URL,
    IMAGE_VARIANT,
    LISTING_SHARDS,
    HttpDownloader,
    image_url,
    images_index,
    listings_lines,
)
from tests.import_support import FakeDownloader, abo_item

SHARD_COUNT = 16
OK_STATUS = 200
MISSING_STATUS = 404
IMAGE_URL = ABO_BASE_URL + "images/original/aa/pic.jpg"


class ShardDownloader:
    def __init__(self) -> None:
        self.requested: list[str] = []

    def fetch(self, url: str) -> bytes:
        self.requested.append(url)
        text = f'{{"item_id": "{url[-9]}"}}\n\n{{"item_id": "{url[-9]}2"}}\n'
        return gzip.compress(text.encode())


class Transport:
    def __init__(self, status: int = OK_STATUS) -> None:
        self.status = status
        self.hits = 0

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.hits += 1
        return httpx.Response(self.status, content=b"image-bytes")


def test_shards_cover_sixteen_files() -> None:
    assert len(LISTING_SHARDS) == SHARD_COUNT


def test_listings_lines_reads_every_shard_and_skips_blank_lines() -> None:
    downloader = ShardDownloader()
    lines = list(listings_lines(downloader))
    assert len(downloader.requested) == SHARD_COUNT
    assert downloader.requested[0] == ABO_BASE_URL + "listings/metadata/listings_0.json.gz"
    assert downloader.requested[-1].endswith("listings_f.json.gz")
    assert len(lines) == SHARD_COUNT * 2
    assert lines[0] == '{"item_id": "0"}'


def test_images_index_maps_ids_to_paths_and_builds_urls() -> None:
    items = [abo_item(1), abo_item(2)]
    index = images_index(FakeDownloader(items))
    assert index == {"img1": "aa/img1.png", "img2": "aa/img2.png"}
    assert image_url(index, "img2") == f"{ABO_BASE_URL}images/{IMAGE_VARIANT}/aa/img2.png"
    assert IMAGE_VARIANT == "original"


def test_image_url_for_unknown_image_raises_not_found() -> None:
    with pytest.raises(NotFound):
        image_url({"img1": "aa/img1.png"}, "img9")


def test_http_downloader_caches_by_url_path(tmp_path: Path) -> None:
    transport = Transport()
    with HttpDownloader(tmp_path, httpx.MockTransport(transport.handle)) as downloader:
        first = downloader.fetch(IMAGE_URL)
        second = downloader.fetch(IMAGE_URL)
    assert first == second == b"image-bytes"
    assert transport.hits == 1
    assert (tmp_path / "images" / "original" / "aa" / "pic.jpg").read_bytes() == first


def test_http_downloader_reuses_cache_across_instances(tmp_path: Path) -> None:
    transport = Transport()
    for _ in range(2):
        with HttpDownloader(tmp_path, httpx.MockTransport(transport.handle)) as downloader:
            downloader.fetch(IMAGE_URL)
    assert transport.hits == 1


def test_http_error_raises_storage_failure_and_caches_nothing(tmp_path: Path) -> None:
    transport = Transport(MISSING_STATUS)
    with (
        HttpDownloader(tmp_path, httpx.MockTransport(transport.handle)) as downloader,
        pytest.raises(StorageFailure),
    ):
        downloader.fetch(IMAGE_URL)
    assert list(tmp_path.rglob("*.jpg")) == []


def test_path_escaping_the_cache_is_refused_before_any_request(tmp_path: Path) -> None:
    transport = Transport()
    cache = tmp_path / "cache"
    with (
        HttpDownloader(cache, httpx.MockTransport(transport.handle)) as downloader,
        pytest.raises(StorageFailure),
    ):
        downloader.fetch(ABO_BASE_URL + "../../escape.txt")
    assert transport.hits == 0
    assert not (tmp_path / "escape.txt").exists()


def test_lost_replace_race_is_a_success_when_the_file_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = Transport()
    winner = tmp_path / "images" / "original" / "aa" / "pic.jpg"

    def lose_race(self: Path, target: Path) -> Path:
        winner.write_bytes(b"image-bytes")
        raise PermissionError("held open by another reader")

    monkeypatch.setattr(Path, "replace", lose_race)
    with HttpDownloader(tmp_path, httpx.MockTransport(transport.handle)) as downloader:
        assert downloader.fetch(IMAGE_URL) == b"image-bytes"
    assert list(tmp_path.rglob("*.part")) == []


def test_failed_replace_without_a_final_file_raises_storage_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = Transport()

    def always_fail(self: Path, target: Path) -> Path:
        raise PermissionError("read-only")

    monkeypatch.setattr(Path, "replace", always_fail)
    with (
        HttpDownloader(tmp_path, httpx.MockTransport(transport.handle)) as downloader,
        pytest.raises(StorageFailure),
    ):
        downloader.fetch(IMAGE_URL)
    assert list(tmp_path.rglob("*.part")) == []
