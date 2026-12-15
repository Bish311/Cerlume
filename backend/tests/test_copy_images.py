import os
import time
from pathlib import Path

import pytest

from app.core.errors import NotFound
from app.core.storage_local import LocalDiskStorage
from scripts import copy_images
from tests.import_support import Recorder
from tests.storage_support import all_keys

PREFIX = "catalog/"
IMAGE_TYPE = "image/webp"
BASE_URL = "http://localhost:8000/images"
AGE_SECONDS = 60


def seed_source(source: Path, names: tuple[str, ...]) -> None:
    for name in names:
        target = source / PREFIX / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(name.encode())


def age_file(path: Path) -> None:
    past = time.time() - AGE_SECONDS
    os.utime(path, (past, past))


def target_storage(tmp_path: Path) -> LocalDiskStorage:
    return LocalDiskStorage(tmp_path / "target", BASE_URL)


async def test_uploads_missing_and_skips_present(tmp_path: Path) -> None:
    source = tmp_path / "source"
    seed_source(source, ("bish1.webp", "bish2.webp"))
    storage = target_storage(tmp_path)
    await storage.open()
    await storage.put("catalog/bish1.webp", b"existing", IMAGE_TYPE)
    age_file(tmp_path / "target" / "catalog" / "bish1.webp")
    report = await copy_images.copy_images(storage, source, False)
    assert (report.uploaded, report.skipped) == (1, 1)
    assert await storage.get("catalog/bish1.webp") == b"existing"
    assert await storage.get("catalog/bish2.webp") == b"bish2.webp"


async def test_dry_run_uploads_nothing_and_logs_keys(tmp_path: Path) -> None:
    source = tmp_path / "source"
    seed_source(source, ("bish1.webp",))
    storage = target_storage(tmp_path)
    await storage.open()
    recorder = Recorder()
    copy_images.logger.addHandler(recorder)
    try:
        report = await copy_images.copy_images(storage, source, True)
    finally:
        copy_images.logger.removeHandler(recorder)
    assert (report.uploaded, report.skipped) == (1, 0)
    assert await all_keys(storage, PREFIX) == []
    assert "would upload catalog/bish1.webp" in recorder.messages


def test_content_type_follows_extension() -> None:
    assert copy_images.content_type_for("catalog/bish1.webp") == IMAGE_TYPE
    assert copy_images.content_type_for("catalog/bish1.bin") == copy_images.DEFAULT_TYPE


def test_main_copies_into_local_target(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "source"
    seed_source(source, ("bish1.webp",))
    env_dir = tmp_path / "env" / "local"
    env_dir.mkdir(parents=True)
    (env_dir / ".env").write_text(
        "DATABASE_URL=postgresql://bish1:file@localhost:54329/cerlume\n"
        "OPENROUTER_API_KEY=file-key\n"
        f"LOCAL_STORAGE_DIR={tmp_path / 'target'}\n"
        f"PUBLIC_IMAGE_BASE_URL={BASE_URL}\n"
        "SUPABASE_URL=http://localhost:54321\n"
        "CORS_ORIGINS=http://localhost:5173\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(copy_images, "ENV_ROOT", tmp_path / "env")
    code = copy_images.main(["--target", "local", "--source", str(source)])
    assert code == 0
    assert (tmp_path / "target" / PREFIX / "bish1.webp").read_bytes() == b"bish1.webp"


def test_cloud_without_env_file_exits_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(copy_images, "ENV_ROOT", tmp_path / "env")
    assert copy_images.main(["--target", "cloud", "--source", str(tmp_path)]) == 1


async def test_missing_source_raises_not_found(tmp_path: Path) -> None:
    storage = target_storage(tmp_path)
    await storage.open()
    with pytest.raises(NotFound):
        await copy_images.copy_images(storage, tmp_path / "none", False)
