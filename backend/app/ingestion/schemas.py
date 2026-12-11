from pydantic import BaseModel, ConfigDict, field_validator

from app.ingestion.vocab import VOCAB, VocabField

MAX_DETAILS_CHARS = 300
MAX_DESCRIPTION_CHARS = 600
VOCAB_FIELDS: tuple[VocabField, ...] = ("category", "colour", "material", "style", "shape")


class Enrichment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_product: bool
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
    for field in VOCAB_FIELDS:
        properties[field]["enum"] = list(VOCAB[field])
    return schema
