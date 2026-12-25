from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, computed_field, field_validator, model_validator

from app.catalog.departments import DepartmentSlug
from app.core.storage_key import card_name
from app.core.text import reject_nul

ProductSource = Literal["abo", "upload"]
Visibility = Literal["public", "private"]

DEFAULT_PAGE_SIZE = 24
MAX_PAGE_SIZE = 100
MAX_OFFSET = 10_000
MAX_INT4 = 2_147_483_647
MAX_TITLE_CHARS = 200
MAX_BRAND_CHARS = 200
MAX_DETAILS_CHARS = 300
MAX_DESCRIPTION_CHARS = 600
PATCH_FIELDS = ("title", "brand", "details", "description", "price_cents", "inventory_count")
EMPTY_PATCH_MESSAGE = "at least one field is required"


class ProductFields(BaseModel):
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
    visibility: Visibility
    created_at: datetime
    updated_at: datetime


class Product(ProductFields):
    is_mine: bool

    @computed_field
    @property
    def card_image_url(self) -> str:
        return card_name(self.image_url)


class ProductRow(ProductFields):
    created_by: UUID | None

    def view(self, viewer_id: UUID | None) -> Product:
        owned = viewer_id is not None and self.created_by == viewer_id
        return Product(**self.model_dump(exclude={"created_by"}), is_mine=owned)


class ProductPage(BaseModel):
    items: list[Product]
    total: int


class DepartmentShelf(BaseModel):
    slug: DepartmentSlug
    name: str
    cover: Product
    items: list[Product]


class DepartmentList(BaseModel):
    departments: list[DepartmentShelf]


class ProductListQuery(BaseModel):
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    offset: int = Field(default=0, ge=0, le=MAX_OFFSET)
    mine: bool = False
    department: DepartmentSlug | None = None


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
    visibility: Visibility


class TextUpdate(BaseModel):
    title: str | None
    brand: str | None
    details: str | None
    description: str | None
    embedding: list[float]


class ProductPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE_CHARS)
    brand: str | None = Field(default=None, max_length=MAX_BRAND_CHARS)
    details: str | None = Field(default=None, max_length=MAX_DETAILS_CHARS)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION_CHARS)
    price_cents: int | None = Field(default=None, ge=0, le=MAX_INT4)
    inventory_count: int | None = Field(default=None, ge=0, le=MAX_INT4)

    @field_validator("title", "brand", "details", "description")
    @classmethod
    def without_nul(cls, value: str | None) -> str | None:
        return reject_nul(value)

    @field_validator("brand")
    @classmethod
    def blank_brand_clears(cls, value: str | None) -> str | None:
        if value is None or value.strip():
            return value
        return ""

    @model_validator(mode="after")
    def require_a_field(self) -> Self:
        for name in PATCH_FIELDS:
            if getattr(self, name) is not None:
                return self
        raise ValueError(EMPTY_PATCH_MESSAGE)
