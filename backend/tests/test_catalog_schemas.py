import pytest
from pydantic import ValidationError

from app.catalog.schemas import NewProduct, ProductPatch


def test_empty_brand_is_treated_as_not_given() -> None:
    patch = ProductPatch(brand="", price_cents=100)
    assert patch.brand is None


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
