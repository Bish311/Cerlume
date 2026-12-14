from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.catalog.schemas import (
    MAX_DESCRIPTION_CHARS,
    MAX_DETAILS_CHARS,
    MAX_INT4,
    MAX_TITLE_CHARS,
    ProductSource,
    Visibility,
)
from app.ingestion.vocab import OTHER, VOCAB

StepName = Literal["validate", "compress", "dedupe", "enrich", "embed", "upsert"]
StepStatus = Literal["running", "done", "skipped"]
IngestMode = Literal["create", "edit_text"]

MAX_KNOWN_ENTRIES = 20
MAX_KNOWN_KEY_CHARS = 64
MAX_KNOWN_VALUE_CHARS = 600
KNOWN_LIMITS = {"details": MAX_DETAILS_CHARS, "description": MAX_DESCRIPTION_CHARS}


class Enrichment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_product: bool
    is_safe: bool
    category: str
    colour: str
    material: str
    style: str
    shape: str
    details: str
    description: str

    @field_validator("details")
    @classmethod
    def check_details(cls, value: str) -> str:
        if len(value) > MAX_DETAILS_CHARS:
            raise ValueError(f"details exceeds {MAX_DETAILS_CHARS} characters")
        return value

    @field_validator("description")
    @classmethod
    def check_description(cls, value: str) -> str:
        if len(value) > MAX_DESCRIPTION_CHARS:
            raise ValueError(f"description exceeds {MAX_DESCRIPTION_CHARS} characters")
        return value


def enrichment_json_schema() -> dict[str, object]:
    schema = Enrichment.model_json_schema()
    properties = schema["properties"]
    for field in VOCAB:
        properties[field]["enum"] = list(VOCAB[field])
    return schema


class Attributes(BaseModel):
    category: str = OTHER
    colour: str = OTHER
    material: str = OTHER
    style: str = OTHER
    shape: str = OTHER
    details: str = ""
    description: str = ""


class IngestInput(BaseModel):
    image: bytes | None = None
    content_type: str | None = None
    title: str = Field(min_length=1, max_length=MAX_TITLE_CHARS)
    brand: str | None = None
    price_cents: int = Field(ge=0, le=MAX_INT4)
    inventory_count: int = Field(ge=0, le=MAX_INT4)
    source: ProductSource
    source_id: str | None = None
    created_by: UUID | None = None
    visibility: Visibility = "public"
    known: dict[str, str] = {}
    product_id: UUID | None = None

    @field_validator("known")
    @classmethod
    def check_known(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > MAX_KNOWN_ENTRIES:
            raise ValueError(f"known exceeds {MAX_KNOWN_ENTRIES} entries")
        for key, text in value.items():
            if len(key) > MAX_KNOWN_KEY_CHARS:
                raise ValueError(f"known key exceeds {MAX_KNOWN_KEY_CHARS} characters")
            if len(text) > KNOWN_LIMITS.get(key, MAX_KNOWN_VALUE_CHARS):
                raise ValueError(f"known value for {key} is too long")
        return value


class UploadFields(BaseModel):
    title: str
    brand: str | None
    price_cents: int
    inventory_count: int


class StepEvent(BaseModel):
    step: StepName
    status: StepStatus
    detail: str = ""


class IngestState(BaseModel):
    data: IngestInput
    mode: IngestMode
    sha: str = ""
    full_webp: bytes = b""
    preview_webp: bytes = b""
    attributes: Attributes = Attributes()
    embedding: list[float] = []
