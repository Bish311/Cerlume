from dataclasses import dataclass
from typing import Literal

from app.core.errors import NotFound

DepartmentSlug = Literal[
    "furniture",
    "decor",
    "kitchen",
    "shoes",
    "bags",
    "electronics",
    "stationery",
    "toys",
    "outdoors",
]


@dataclass(frozen=True)
class Department:
    slug: DepartmentSlug
    name: str
    cover: str
    categories: tuple[str, ...]


DEPARTMENTS: tuple[Department, ...] = (
    Department(
        "furniture",
        "Furniture",
        "sofa",
        (
            "sofa",
            "armchair",
            "side-table",
            "coffee-table",
            "dining-table",
            "dining-chair",
            "stool",
            "bench",
            "bed",
            "mattress",
            "shelf",
            "bookcase",
            "desk",
            "office-chair",
            "cabinet",
            "dresser",
            "tv-stand",
        ),
    ),
    Department(
        "decor",
        "Decor",
        "mirror",
        ("rug", "lamp", "mirror", "curtain", "cushion", "vase", "planter"),
    ),
    Department("kitchen", "Kitchen", "cookware", ("cookware", "kitchen-tool", "knife", "cup")),
    Department("shoes", "Shoes", "shoes", ("shoes", "boots", "sandals")),
    Department("bags", "Bags", "backpack", ("handbag", "backpack", "wallet", "hat")),
    Department(
        "electronics",
        "Electronics",
        "headphones",
        (
            "headphones",
            "speaker",
            "keyboard",
            "mouse",
            "computer-accessory",
            "tripod",
            "phone-case",
        ),
    ),
    Department("stationery", "Stationery", "pen", ("stationery", "pen", "notebook")),
    Department("toys", "Toys", "toy", ("toy", "puzzle")),
    Department("outdoors", "Outdoors", "tent", ("tent", "sleeping-bag", "camping-gear")),
)


def department_categories(slug: DepartmentSlug) -> tuple[str, ...]:
    for department in DEPARTMENTS:
        if department.slug == slug:
            return department.categories
    raise NotFound(f"no department {slug}")
