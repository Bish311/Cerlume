from uuid import UUID

from app.catalog.schemas import Product
from app.core.deps import AppDeps
from eval.grade_cache import GradeCache, text_digest
from eval.judge import JudgeResult, grade_pool
from eval.schemas import SLICE_IMAGE, QueryRow

FACT_JOINER = "; "
PHOTO_ONLY = "a photo of this product: "
PHOTO_WITH_TEXT = "{text}, shown with a photo of this product: "


def product_facts(product: Product) -> str:
    parts = [product.title]
    for value in (product.brand, product.category, product.colour, product.material):
        if value:
            parts.append(value)
    return FACT_JOINER.join(parts)


def judge_text(row: QueryRow, source: Product | None) -> str:
    if source is None:
        return row.query
    if row.slice == SLICE_IMAGE:
        return PHOTO_ONLY + product_facts(source)
    return PHOTO_WITH_TEXT.format(text=row.query) + product_facts(source)


def text_sha(text: str) -> str:
    return text_digest(text)


def base_relevant(row: QueryRow, sha: str) -> dict[str, int]:
    if row.judged_text_sha is None or row.judged_text_sha == sha:
        return row.relevant
    return {}


def merge_relevant(
    pooled: list[str], grades: dict[str, int], existing: dict[str, int], keep_existing: bool
) -> dict[str, int]:
    merged = dict(existing)
    for product_id in pooled:
        if product_id in grades and not (keep_existing and product_id in existing):
            merged[product_id] = grades[product_id]
    return merged


def split_cached(
    cache: GradeCache, text: str, products: list[Product]
) -> tuple[dict[str, int], list[Product]]:
    known: dict[str, int] = {}
    todo: list[Product] = []
    for product in products:
        cached = cache.get(text, str(product.id))
        if cached is None:
            todo.append(product)
        else:
            known[str(product.id)] = cached
    return known, todo


async def label_pool(
    deps: AppDeps, cache: GradeCache, text: str, products: list[Product]
) -> JudgeResult:
    grades, todo = split_cached(cache, text, products)
    if not todo:
        return JudgeResult(grades, [])
    result = await grade_pool(deps.llm, deps.settings, text, todo)
    for product_id, grade in result.grades.items():
        cache.put(text, product_id, grade)
        grades[product_id] = grade
    cache.save()
    return JudgeResult(grades, result.missing)


def to_uuids(ids: list[str]) -> list[UUID]:
    uuids: list[UUID] = []
    for item in ids:
        uuids.append(UUID(item))
    return uuids
