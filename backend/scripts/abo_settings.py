from pathlib import Path
from typing import Any

from pydantic import ValidationError
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

from app.core.config import Settings

ENV_FILE_OPTION = "_env_file"


class TargetSettings(Settings):
    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings, dotenv_settings)


def load_settings(env_file: Path) -> Settings:
    if env_file.is_file():
        options: dict[str, Any] = {ENV_FILE_OPTION: env_file}
        return TargetSettings(**options)
    fallback: dict[str, Any] = {ENV_FILE_OPTION: None}
    return Settings(**fallback)


def invalid_fields(error: ValidationError) -> list[str]:
    names: list[str] = []
    for detail in error.errors(include_input=False, include_url=False):
        names.append(str(detail["loc"][0]) if detail["loc"] else "")
    return names
