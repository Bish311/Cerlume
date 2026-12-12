from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts.abo_settings import invalid_fields, load_settings

FILE_DATABASE_URL = "postgresql://bish1:file@localhost:54329/cerlume"
SHELL_DATABASE_URL = "postgres://localshell"
SECRET_VALUE = "bishwayan2-secret-dim"
REQUIRED = (
    f"DATABASE_URL={FILE_DATABASE_URL}\n"
    "OPENROUTER_API_KEY=file-key\n"
    "LOCAL_STORAGE_DIR=/tmp/bish1\n"
    "PUBLIC_IMAGE_BASE_URL=http://localhost:8000/images\n"
    "SUPABASE_URL=http://localhost:54321\n"
    "CORS_ORIGINS=http://localhost:5173\n"
)


def write_env(tmp_path: Path, extra: str = "") -> Path:
    path = tmp_path / ".env"
    path.write_text(REQUIRED + extra, encoding="utf-8")
    return path


def test_target_file_beats_process_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", SHELL_DATABASE_URL)
    monkeypatch.setenv("OPENROUTER_API_KEY", "shell-key")
    settings = load_settings(write_env(tmp_path))
    assert settings.database_url == FILE_DATABASE_URL
    assert settings.openrouter_api_key == "file-key"


def test_invalid_fields_name_fields_but_never_values(tmp_path: Path) -> None:
    path = write_env(tmp_path, f"EMBED_DIM={SECRET_VALUE}\n")
    with pytest.raises(ValidationError) as caught:
        load_settings(path)
    fields = invalid_fields(caught.value)
    assert fields == ["embed_dim"]
    assert SECRET_VALUE not in str(fields)
