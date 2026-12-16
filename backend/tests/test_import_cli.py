import gzip
import json
from pathlib import Path

import pytest

from scripts import import_abo
from scripts.abo_download import LISTING_SHARDS, LISTING_URL
from scripts.abo_report import ImportReport
from tests.import_support import Recorder

SECRET_VALUE = "bishwayan2-secret-dim"
DRY_RUN_ITEMS = 2
ARGPARSE_ERROR_CODE = 2


def listing_line(number: int) -> str:
    record = {
        "item_id": f"B0Bish{number}",
        "item_name": [{"language_tag": "en_US", "value": f"Bish{number} Chair"}],
        "product_type": [{"value": "CHAIR"}],
        "main_image_id": f"img{number}",
    }
    return json.dumps(record)


def seed_cache(cache: Path) -> None:
    for shard in LISTING_SHARDS:
        target = cache / "listings" / "metadata" / f"listings_{shard}.json.gz"
        target.parent.mkdir(parents=True, exist_ok=True)
        lines = ""
        if shard == "0":
            lines = listing_line(1) + "\n" + listing_line(2) + "\n"
        target.write_bytes(gzip.compress(lines.encode()))
    assert LISTING_URL.format(shard="0").endswith("listings_0.json.gz")


def record_logs() -> Recorder:
    recorder = Recorder()
    import_abo.logger.addHandler(recorder)
    return recorder


def test_dry_run_plans_counts_without_database_or_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    seed_cache(cache)
    monkeypatch.setattr(import_abo, "ENV_ROOT", tmp_path / "env")

    def refuse_deps(*args: object) -> None:
        raise AssertionError("dry run must not build dependencies")

    monkeypatch.setattr(import_abo, "open_deps", refuse_deps)
    recorder = record_logs()
    try:
        code = import_abo.main(
            ["--target", "local", "--limit", "10", "--dry-run", "--cache-dir", str(cache)]
        )
    finally:
        import_abo.logger.removeHandler(recorder)
    assert code == 0
    assert f"selected {DRY_RUN_ITEMS} items: {{'CHAIR': {DRY_RUN_ITEMS}}}" in recorder.messages


def wider_cache(cache: Path) -> None:
    for shard in LISTING_SHARDS:
        target = cache / "listings" / "metadata" / f"listings_{shard}.json.gz"
        target.parent.mkdir(parents=True, exist_ok=True)
        lines = ""
        if shard == "0":
            record = {
                "item_id": "B0BishShoe",
                "item_name": [{"language_tag": "en_US", "value": "Bish1 Shoe"}],
                "product_type": [{"value": "SHOES"}],
                "main_image_id": "imgshoe",
            }
            lines = json.dumps(record) + "\n" + listing_line(1) + "\n"
        target.write_bytes(gzip.compress(lines.encode()))


def test_wider_batch_dry_run_selects_only_the_new_types(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    wider_cache(cache)
    monkeypatch.setattr(import_abo, "ENV_ROOT", tmp_path / "env")
    recorder = record_logs()
    try:
        argv = ["--target", "local", "--batch", "wider", "--dry-run", "--cache-dir", str(cache)]
        code = import_abo.main(argv)
    finally:
        import_abo.logger.removeHandler(recorder)
    assert code == 0
    assert "selected 1 items: {'SHOES': 1}" in recorder.messages


def test_limit_is_refused_for_the_wider_batch(tmp_path: Path) -> None:
    argv = ["--target", "local", "--batch", "wider", "--limit", "5", "--dry-run"]
    with pytest.raises(SystemExit) as raised:
        import_abo.main([*argv, "--cache-dir", str(tmp_path)])
    assert raised.value.code == ARGPARSE_ERROR_CODE


def test_invalid_settings_are_logged_by_field_name_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_dir = tmp_path / "env" / "local"
    env_dir.mkdir(parents=True)
    (env_dir / ".env").write_text(f"EMBED_DIM={SECRET_VALUE}\n", encoding="utf-8")
    monkeypatch.setattr(import_abo, "ENV_ROOT", tmp_path / "env")
    recorder = record_logs()
    try:
        code = import_abo.main(["--target", "local", "--cache-dir", str(tmp_path / "cache")])
    finally:
        import_abo.logger.removeHandler(recorder)
    joined = " ".join(recorder.messages)
    assert code == 1
    assert "embed_dim" in joined
    assert "database_url" in joined
    assert SECRET_VALUE not in joined


def test_cloud_without_env_file_exits_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(import_abo, "ENV_ROOT", tmp_path / "env")
    assert import_abo.main(["--target", "cloud", "--dry-run"]) == 1


def test_local_import_without_env_file_exits_one_without_touching_anything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://localshell")
    monkeypatch.setattr(import_abo, "ENV_ROOT", tmp_path / "env")

    def refuse_deps(*args: object) -> None:
        raise AssertionError("must not build dependencies")

    monkeypatch.setattr(import_abo, "open_deps", refuse_deps)
    recorder = record_logs()
    try:
        code = import_abo.main(["--target", "local", "--cache-dir", str(tmp_path / "cache")])
    finally:
        import_abo.logger.removeHandler(recorder)
    assert code == 1
    assert "does not exist" in " ".join(recorder.messages)


def run_with_report(report: ImportReport, monkeypatch: pytest.MonkeyPatch) -> int:
    async def fake_run(*args: object) -> ImportReport:
        return report

    monkeypatch.setattr(import_abo, "run", fake_run)
    return import_abo.main(["--target", "local", "--dry-run"])


def test_rejections_alone_exit_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    assert run_with_report(ImportReport(2, 0, [], [], ["B0Bish1"]), monkeypatch) == 0


def test_failures_and_unattempted_items_still_exit_one(monkeypatch: pytest.MonkeyPatch) -> None:
    assert run_with_report(ImportReport(0, 0, ["B0Bish1"], [], ["B0Bish2"]), monkeypatch) == 1
    assert run_with_report(ImportReport(0, 0, [], ["B0Bish1"]), monkeypatch) == 1
