import pytest
from pydantic import ValidationError

from app.catalog.schemas import MAX_INT4
from app.ingestion.schemas import (
    MAX_DESCRIPTION_CHARS,
    MAX_DETAILS_CHARS,
    MAX_KNOWN_ENTRIES,
    MAX_KNOWN_KEY_CHARS,
    MAX_KNOWN_VALUE_CHARS,
    IngestInput,
)


def build(known: dict[str, str]) -> IngestInput:
    return IngestInput(
        title="Bish1 Lamp",
        price_cents=100,
        inventory_count=1,
        source="upload",
        visibility="private",
        known=known,
    )


def test_known_within_bounds_is_accepted() -> None:
    known = {"details": "d" * MAX_DETAILS_CHARS, "description": "x" * MAX_DESCRIPTION_CHARS}
    assert build(known).known == known


def test_known_details_over_limit_rejected() -> None:
    with pytest.raises(ValidationError, match="details"):
        build({"details": "d" * (MAX_DETAILS_CHARS + 1)})


def test_known_description_over_limit_rejected() -> None:
    with pytest.raises(ValidationError, match="description"):
        build({"description": "x" * (MAX_DESCRIPTION_CHARS + 1)})


def test_known_too_many_entries_rejected() -> None:
    known: dict[str, str] = {}
    for index in range(MAX_KNOWN_ENTRIES + 1):
        known[f"key{index}"] = "v"
    with pytest.raises(ValidationError, match="entries"):
        build(known)


def test_known_long_key_rejected() -> None:
    with pytest.raises(ValidationError, match="key"):
        build({"k" * (MAX_KNOWN_KEY_CHARS + 1): "v"})


def test_known_long_value_rejected() -> None:
    with pytest.raises(ValidationError, match="value"):
        build({"brand_note": "v" * (MAX_KNOWN_VALUE_CHARS + 1)})


@pytest.mark.parametrize("field", ["price_cents", "inventory_count"])
def test_money_and_stock_are_bounded_to_int4(field: str) -> None:
    values: dict[str, object] = {
        "title": "Bish1 Lamp",
        "source": "upload",
        "visibility": "public",
        "price_cents": 100,
        "inventory_count": 1,
    }
    values[field] = MAX_INT4 + 1
    with pytest.raises(ValidationError, match=field):
        IngestInput.model_validate(values)


def test_visibility_is_required() -> None:
    with pytest.raises(ValidationError, match="visibility"):
        IngestInput.model_validate(
            {"title": "Bish1 Lamp", "price_cents": 100, "inventory_count": 1, "source": "upload"}
        )
