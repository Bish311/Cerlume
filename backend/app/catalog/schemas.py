from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

ProductSource = Literal["abo", "upload"]


class Product(BaseModel):
    id: UUID
    source: ProductSource | None
    title: str
    brand: str | None
    price_cents: int
    inventory_count: int
    image_url: str
    category: str | None
    colour: str | None
    material: str | None
    style: str | None
    shape: str | None
    details: str | None
    description: str | None
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime


class ProductPage(BaseModel):
    items: list[Product]
    total: int


class NewProduct(BaseModel):
    source: ProductSource
    source_id: str | None = None
    title: str
    brand: str | None = None
    price_cents: int
    inventory_count: int = 0
    image_key: str
    image_url: str
    image_sha256: str | None = None
    category: str | None = None
    colour: str | None = None
    material: str | None = None
    style: str | None = None
    shape: str | None = None
    details: str | None = None
    description: str | None = None
    embedding: list[float]
    created_by: UUID | None = None


class TextUpdate(BaseModel):
    title: str
    brand: str | None
    details: str
    description: str
    embedding: list[float]
