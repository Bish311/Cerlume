import json

from app.core.config import Settings
from app.export_openapi import render_schema
from app.main import create_app


def test_schema_is_stable_json_with_search_and_catalogue_paths(settings: Settings) -> None:
    app = create_app(settings)
    rendered = render_schema(app)
    assert rendered == render_schema(app)
    schema = json.loads(rendered)
    assert "/api/search" in schema["paths"]
    assert "/api/products/{product_id}" in schema["paths"]
    assert "Product" in schema["components"]["schemas"]
