from app.ingestion.embed_text import build_embed_text
from app.ingestion.schemas import Attributes


def test_joins_title_brand_attributes_details_and_description() -> None:
    attributes = Attributes(
        category="side-table",
        colour="brown",
        material="wood",
        style="modern",
        shape="round",
        details="Four tapered legs",
        description="A small table",
    )
    text = build_embed_text("Bish1 Table", "Bishwayan2 Works", attributes)
    assert text == (
        "Bish1 Table, Bishwayan2 Works, side-table, brown, wood, modern, round, "
        "Four tapered legs, A small table"
    )


def test_skips_other_empty_and_missing_brand() -> None:
    attributes = Attributes(category="lamp", colour="other", details="  ")
    assert build_embed_text("Bish1 Lamp", None, attributes) == "Bish1 Lamp, lamp"


def test_title_only_when_nothing_else_known() -> None:
    assert build_embed_text("Bish1 Lamp", None, Attributes()) == "Bish1 Lamp"
