import pytest
from pydantic import ValidationError

from app.catalog.schemas import NewProduct, ProductPatch
from app.core.storage_key import card_name


@pytest.mark.parametrize("brand", ["", "   "])
def test_blank_brand_alone_is_a_request_to_clear_it(brand: str) -> None:
    assert ProductPatch(brand=brand).brand == ""


def test_missing_or_null_brand_is_not_given() -> None:
    assert ProductPatch(price_cents=100).brand is None
    assert ProductPatch(brand=None, price_cents=100).brand is None


def test_named_brand_is_kept() -> None:
    assert ProductPatch(brand="Bishwayan2 Works").brand == "Bishwayan2 Works"


def test_new_product_requires_visibility() -> None:
    with pytest.raises(ValidationError):
        NewProduct.model_validate(
            {
                "source": "upload",
                "title": "Bish1 Walnut Side Table",
                "price_cents": 12900,
                "image_key": "bish1-table.webp",
                "image_url": "http://localhost:8000/images/bish1-table.webp",
                "embedding": [0.0],
            }
        )


@pytest.mark.parametrize(
    ("name", "card"),
    [
        ("catalog/shared/abc.webp", "catalog/shared/abc-card.webp"),
        (
            "http://localhost:8000/images/a.webp.webp",
            "http://localhost:8000/images/a.webp-card.webp",
        ),
        ("https://img.test/chair.jpg", "https://img.test/chair.jpg"),
    ],
)
def test_card_name_swaps_only_the_webp_ending(name: str, card: str) -> None:
    assert card_name(name) == card
