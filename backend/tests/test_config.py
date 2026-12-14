from pathlib import Path
from typing import Any

import pytest

from app.core.config import RESERVE_MICROUSD, Settings
from tests.db import NO_ENV_FILE

CHAT_RESERVE = 5000
DEFAULT_LIVE_MODEL = Settings.model_fields["live_model"].default


def test_empty_env_values_fall_back_to_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("LIVE_MODEL", "")
    monkeypatch.setenv("PROVIDER_ORDER", "")
    settings = Settings(
        **NO_ENV_FILE,
        database_url="postgresql://bish1:secret@localhost:5432/cerlume_test",
        openrouter_api_key="test-key",
        local_storage_dir=tmp_path,
        public_image_base_url="http://localhost:8000/images",
        supabase_url="http://localhost:54321",
        cors_origins=["http://localhost:5173"],
    )
    assert settings.live_model == DEFAULT_LIVE_MODEL
    assert settings.provider_order == []


def build_settings(tmp_path: Path) -> Settings:
    fields: dict[str, Any] = {
        "database_url": "postgresql://bish1:secret@localhost:5432/cerlume_test",
        "openrouter_api_key": "test-key",
        "local_storage_dir": tmp_path,
        "public_image_base_url": "http://localhost:8000/images",
        "supabase_url": "http://localhost:54321",
    }
    return Settings(**NO_ENV_FILE, **fields)


def test_cors_origins_parse_from_comma_separated_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a, http://b")
    assert build_settings(tmp_path).cors_origins == ["http://a", "http://b"]


def test_provider_order_empty_env_is_empty_list(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a")
    monkeypatch.setenv("PROVIDER_ORDER", "")
    assert build_settings(tmp_path).provider_order == []


def test_provider_order_parses_comma_separated_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a")
    monkeypatch.setenv("PROVIDER_ORDER", "x,y")
    assert build_settings(tmp_path).provider_order == ["x", "y"]


def test_partial_reserve_env_merges_over_the_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a")
    monkeypatch.setenv("RESERVE_MICROUSD", f'{{"chat": {CHAT_RESERVE}}}')
    reserves = build_settings(tmp_path).reserve_microusd
    assert reserves["chat"] == CHAT_RESERVE
    assert reserves["parse_query"] == RESERVE_MICROUSD["parse_query"]
    assert reserves.keys() == RESERVE_MICROUSD.keys()
