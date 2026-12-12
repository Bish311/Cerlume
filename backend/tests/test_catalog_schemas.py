from app.catalog.schemas import ProductPatch


def test_empty_brand_is_treated_as_not_given() -> None:
    patch = ProductPatch(brand="", price_cents=100)
    assert patch.brand is None


def test_named_brand_is_kept() -> None:
    assert ProductPatch(brand="Bishwayan2 Works").brand == "Bishwayan2 Works"
