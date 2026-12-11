from pathlib import Path

import pytest

from app.core.config import Settings

DEFAULT_LIVE_MODEL = "openai/gpt-6-luna"


def test_empty_env_values_fall_back_to_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("LIVE_MODEL", "")
    monkeypatch.setenv("PROVIDER_ORDER", "")
    settings = Settings(
        database_url="postgresql://bish1:secret@localhost:5432/cerlume_test",
        openrouter_api_key="test-key",
        local_storage_dir=tmp_path,
        public_image_base_url="http://localhost:8000/images",
        supabase_url="http://localhost:54321",
        cors_origins=["http://localhost:5173"],
    )
    assert settings.live_model == DEFAULT_LIVE_MODEL
    assert settings.provider_order == []
