from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, cast

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ENV_ONLY: dict[str, Any] = {}
RESERVE_MICROUSD = {
    "enrich": 2000,
    "parse_query": 500,
    "embed": 200,
    "chat": 3000,
    "eval_judge": 10_000,
    "eval_paraphrase": 500,
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str
    openrouter_api_key: str
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    live_model: str = "openai/gpt-6-luna"
    judge_model: str = "openai/gpt-6.1-terra"
    embed_model: str = "google/gemini-embedding-2"
    embed_dim: int = 1024
    parser_reasoning: Literal["none", "low", "medium"] = "none"
    judge_reasoning: Literal["low", "medium"] = "medium"
    enrich_reasoning: Literal["low", "medium"] = "medium"
    chat_reasoning: Literal["low", "medium"] = "low"
    provider_order: Annotated[list[str], NoDecode] = Field(default_factory=list)
    daily_budget_microusd: int = 150_000
    reserve_microusd: dict[str, int] = Field(default_factory=RESERVE_MICROUSD.copy)
    storage_driver: Literal["local", "r2"] = "local"
    local_storage_dir: Path
    public_image_base_url: str
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = ""
    supabase_url: str
    supabase_jwt_secret: str = ""
    supabase_service_role_key: str = ""
    reset_secret: str = ""
    cors_origins: Annotated[list[str], NoDecode]
    redis_url: str = ""
    query_cache_ttl_s: int = 86_400
    otel_endpoint: str = ""
    trusted_proxy_hops: int = 0

    @field_validator("reserve_microusd", mode="before")
    @classmethod
    def merge_reserves(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value
        merged = RESERVE_MICROUSD.copy()
        merged.update(cast("dict[str, int]", value))
        return merged

    @field_validator("provider_order", "cors_origins", mode="before")
    @classmethod
    def split_comma_separated(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        parts: list[str] = []
        for raw in value.split(","):
            part = raw.strip()
            if part:
                parts.append(part)
        return parts


@lru_cache
def get_settings() -> Settings:
    return Settings(**ENV_ONLY)
