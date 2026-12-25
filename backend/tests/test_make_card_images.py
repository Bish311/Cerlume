import io
from pathlib import Path

import pytest
from PIL import Image

from app.core.storage_local import LocalDiskStorage
from scripts import make_card_images
from tests.import_support import Recorder
from tests.ingest_support import encode_png
from tests.storage_support import all_keys
from tests.test_copy_images import BASE_URL, PREFIX, age_file

LARGE = (800, 600)
SMALL = (120, 90)


def webp(size: tuple[int, int]) -> bytes:
    buffer = io.BytesIO()
    with Image.open(io.BytesIO(encode_png(size))) as image:
        image.save(buffer, format="WEBP")
    return buffer.getvalue()


def seed(root: Path, files: dict[str, bytes]) -> None:
    for name, data in files.items():
        path = root / PREFIX / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        age_file(path)


async def opened(root: Path) -> LocalDiskStorage:
    storage = LocalDiskStorage(root, BASE_URL)
    await storage.open()
    return storage


def size_of(data: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(data)) as image:
        return image.size


async def test_makes_missing_copies_only(tmp_path: Path) -> None:
    seed(
        tmp_path,
        {
            "bish1.webp": webp(LARGE),
            "bish2.webp": webp(SMALL),
            "bish3.webp": webp(LARGE),
            "bish3-card.webp": b"existing",
            "notes.txt": b"not an image",
        },
    )
    storage = await opened(tmp_path)
    report = await make_card_images.make_card_images(storage, False)
    assert (report.made, report.skipped, report.failed) == (2, 1, 0)
    assert size_of(await storage.get("catalog/bish1-card.webp")) == (400, 300)
    assert size_of(await storage.get("catalog/bish2-card.webp")) == SMALL
    assert await storage.get("catalog/bish3-card.webp") == b"existing"
    assert "catalog/bish3-card-card.webp" not in await all_keys(storage, PREFIX)
    again = await make_card_images.make_card_images(storage, False)
    assert (again.made, again.skipped) == (0, 3)


async def test_dry_run_writes_nothing_and_logs_keys(tmp_path: Path) -> None:
    seed(tmp_path, {"bish1.webp": webp(LARGE)})
    storage = await opened(tmp_path)
    recorder = Recorder()
    make_card_images.logger.addHandler(recorder)
    try:
        report = await make_card_images.make_card_images(storage, True)
    finally:
        make_card_images.logger.removeHandler(recorder)
    assert (report.made, report.skipped, report.failed) == (1, 0, 0)
    assert await all_keys(storage, PREFIX) == ["catalog/bish1.webp"]
    assert "would make catalog/bish1-card.webp" in recorder.messages


async def test_unreadable_image_is_counted_and_the_rest_still_made(tmp_path: Path) -> None:
    seed(tmp_path, {"bish1.webp": b"broken", "bish2.webp": webp(LARGE)})
    storage = await opened(tmp_path)
    report = await make_card_images.make_card_images(storage, False)
    assert (report.made, report.failed) == (1, 1)


async def test_image_removed_during_the_run_is_counted_and_the_rest_still_made(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(tmp_path, {"bish1.webp": webp(LARGE), "bish2.webp": webp(LARGE)})
    storage = await opened(tmp_path)
    get = storage.get

    async def vanishing(key: str) -> bytes:
        if key == "catalog/bish1.webp":
            (tmp_path / key).unlink()
        return await get(key)

    monkeypatch.setattr(storage, "get", vanishing)
    report = await make_card_images.make_card_images(storage, False)
    assert (report.made, report.failed) == (1, 1)
    assert await all_keys(storage, PREFIX) == ["catalog/bish2-card.webp", "catalog/bish2.webp"]


@pytest.mark.parametrize(("data", "code"), [(webp(LARGE), 0), (b"broken", 1)])
def test_main_runs_against_local_target(
    data: bytes, code: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(tmp_path / "target", {"bish1.webp": data})
    env_dir = tmp_path / "env" / "local"
    env_dir.mkdir(parents=True)
    (env_dir / ".env").write_text(
        "DATABASE_URL=postgresql://bish1:file@localhost:1/cerlume\n"
        "OPENROUTER_API_KEY=file-key\n"
        f"LOCAL_STORAGE_DIR={tmp_path / 'target'}\n"
        f"PUBLIC_IMAGE_BASE_URL={BASE_URL}\n"
        "SUPABASE_URL=http://localhost:54321\n"
        "CORS_ORIGINS=http://localhost:5173\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(make_card_images, "ENV_ROOT", tmp_path / "env")
    assert make_card_images.main(["--target", "local"]) == code
    assert (tmp_path / "target" / PREFIX / "bish1-card.webp").exists() is (code == 0)


def test_cloud_without_env_file_exits_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(make_card_images, "ENV_ROOT", tmp_path / "env")
    assert make_card_images.main(["--target", "cloud"]) == 1
