from app.ingestion.schemas import Attributes
from app.ingestion.vocab import OTHER

SEPARATOR = ", "


def build_embed_text(title: str, brand: str | None, attributes: Attributes) -> str:
    parts = [title, brand or ""]
    for value in (
        attributes.category,
        attributes.colour,
        attributes.material,
        attributes.style,
        attributes.shape,
    ):
        if value != OTHER:
            parts.append(value)
    parts.append(attributes.details)
    parts.append(attributes.description)
    kept: list[str] = []
    for part in parts:
        if part.strip():
            kept.append(part.strip())
    return SEPARATOR.join(kept)
