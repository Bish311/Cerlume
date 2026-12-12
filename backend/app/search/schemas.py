from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from app.catalog.schemas import MAX_INT4, Product
from app.ingestion.vocab import CATEGORY, COLOUR, MATERIAL, OTHER, SHAPE, STYLE, VOCAB

MAX_QUERY_CHARS = 300
MAX_SESSION_ID_CHARS = 128
INVERTED_PRICE_MESSAGE = "price_min_cents must not exceed price_max_cents"
UNKNOWN_VALUE_MESSAGE = "value is not in the vocabulary"
NUL_CHARACTER = "\x00"
NUL_MESSAGE = "value must not contain NUL characters"
MISSING_QUERY_MESSAGE = "provide text or an image"
VOCAB_BY_FIELD: dict[str, tuple[str, ...]] = {
    "category": CATEGORY,
    "colour": COLOUR,
    "material": MATERIAL,
    "style": STYLE,
    "shape": SHAPE,
}

SearchConfig = Literal["vector_only", "hybrid", "hybrid_parser"]
SoftField = Literal["category", "colour", "material", "style", "shape"]
FilterField = Literal[
    "category",
    "colour",
    "material",
    "style",
    "shape",
    "price_min_cents",
    "price_max_cents",
    "in_stock",
]


class SearchFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str | None = None
    colour: str | None = None
    material: str | None = None
    style: str | None = None
    shape: str | None = None
    price_min_cents: int | None = Field(default=None, ge=0, le=MAX_INT4)
    price_max_cents: int | None = Field(default=None, ge=0, le=MAX_INT4)
    in_stock: bool | None = None

    @field_validator("category", "colour", "material", "style", "shape")
    @classmethod
    def in_vocab(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        if info.field_name is None or value not in VOCAB_BY_FIELD[info.field_name]:
            raise ValueError(UNKNOWN_VALUE_MESSAGE)
        return value

    @model_validator(mode="after")
    def ordered_price_bounds(self) -> Self:
        low, high = self.price_min_cents, self.price_max_cents
        if low is not None and high is not None and low > high:
            raise ValueError(INVERTED_PRICE_MESSAGE)
        return self


class ParsedQuery(SearchFilters):
    text: str


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, max_length=MAX_QUERY_CHARS)
    image: bytes | None = None
    filters: SearchFilters = Field(default_factory=SearchFilters)
    cleared: list[FilterField] = []
    config: SearchConfig = "hybrid_parser"
    session_id: str | None = Field(default=None, max_length=MAX_SESSION_ID_CHARS)
    use_cache: bool = True

    @field_validator("text", "session_id")
    @classmethod
    def without_nul(cls, value: str | None) -> str | None:
        if value is not None and NUL_CHARACTER in value:
            raise ValueError(NUL_MESSAGE)
        return value

    @model_validator(mode="after")
    def has_query(self) -> Self:
        if self.text is None and self.image is None:
            raise ValueError(MISSING_QUERY_MESSAGE)
        return self


class SearchHit(BaseModel):
    product: Product
    score: float


class SearchResponse(BaseModel):
    hits: list[SearchHit]
    parsed: SearchFilters
    relaxed: list[SoftField]
    trace_id: str


class FilterPlan(BaseModel):
    hard: SearchFilters
    soft: SearchFilters


class ParsedQueryWire(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    category: str | None
    colour: str | None
    material: str | None
    style: str | None
    shape: str | None
    price_min_cents: int | None
    price_max_cents: int | None
    in_stock: bool | None


def parsed_query_json_schema() -> dict[str, object]:
    schema = ParsedQueryWire.model_json_schema()
    properties = schema["properties"]
    for field in VOCAB:
        allowed = list(VOCAB[field])
        allowed.remove(OTHER)
        properties[field] = {"anyOf": [{"type": "string", "enum": allowed}, {"type": "null"}]}
    return schema
