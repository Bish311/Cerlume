from uuid import UUID

from app.catalog.departments import DEPARTMENTS
from app.catalog.repo_read import PRODUCT_COLUMNS, Executor, to_product
from app.catalog.schemas import Product

COLUMNS_SQL = ", ".join(PRODUCT_COLUMNS)
SHELF_ITEMS_SQL = (
    "select * from (select *, row_number() over"
    " (partition by department order by turn, created_at desc, id) as position"
    " from (select "
    + COLUMNS_SQL
    + ", department, row_number() over (partition by category order by created_at desc, id) as turn"
    " from products"
    " join unnest($1::text[], $2::text[]) as pairs(department, member) on category = member"
    " where visibility = 'public') as turns) as ranked"
    " where position <= $3 order by department, position"
)
COVERS_SQL = (
    "select distinct on (category) "
    + COLUMNS_SQL
    + " from products where visibility = 'public' and category = any($1::text[])"
    " order by category, created_at desc, id"
)


async def list_shelf_items(
    conn: Executor, size: int, viewer_id: UUID | None
) -> dict[str, list[Product]]:
    slugs: list[str] = []
    categories: list[str] = []
    for department in DEPARTMENTS:
        for category in department.categories:
            slugs.append(department.slug)
            categories.append(category)
    shelves: dict[str, list[Product]] = {}
    for record in await conn.fetch(SHELF_ITEMS_SQL, slugs, categories, size):
        shelves.setdefault(record["department"], []).append(to_product(record, viewer_id))
    return shelves


async def list_covers(conn: Executor, viewer_id: UUID | None) -> dict[str, Product]:
    categories: list[str] = []
    for department in DEPARTMENTS:
        categories.append(department.cover)
    covers: dict[str, Product] = {}
    for record in await conn.fetch(COVERS_SQL, categories):
        covers[record["category"]] = to_product(record, viewer_id)
    return covers
