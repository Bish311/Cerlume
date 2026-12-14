from typing import Any

import asyncpg
from pydantic import BaseModel

from app.catalog.schemas import Product
from app.core.errors import CerlumeError
from app.core.llm_types import JsonRequest
from eval.schemas import (
    AboProduct,
    CallRate,
    CallRates,
    EvalRun,
    JudgeGrade,
    JudgeOutput,
    MetricCi,
    QueryResult,
    QueryRow,
    SliceResult,
)
from scripts.abo_alt_images import OffCatalogImage
from tests.fakes import FakeLlm
from tests.search_support import seed_lamps

DAY = "2026-12-12"
COMMIT = "7ae6910"
LABELS = "judge-only, unverified"
LIVE_MODEL = "openai/gpt-6-luna"
EMBED_MODEL = "google/gemini-embedding-2"
JUDGE_MODEL = "openai/gpt-6.1-terra"
PRODUCT_A = "11111111-1111-1111-1111-111111111111"
PRODUCT_B = "22222222-2222-2222-2222-222222222222"
PRODUCT_C = "33333333-3333-3333-3333-333333333333"


def metric(mean: float, low: float, high: float) -> MetricCi:
    return MetricCi(mean=mean, low=low, high=high)


def slice_result(name: str, cost: int = 800_000) -> SliceResult:
    return SliceResult(
        slice=name,
        queries=50,
        scored=45,
        recall=metric(0.812, 0.7, 0.9),
        ndcg=metric(0.7, 0.6, 0.8),
        mrr=metric(0.6, 0.5, 0.7),
        judged=0.95,
        abstain_rate=0.1,
        p50_ms=120.0,
        p95_ms=340.5,
        cost_per_1k_microusd=cost,
    )


def eval_run(degraded: int = 0) -> EvalRun:
    return EvalRun(
        run_id="abc12345",
        date=DAY,
        commit=COMMIT,
        config="hybrid_parser",
        split="dev",
        cache="off",
        replay=None,
        live_model=LIVE_MODEL,
        parser_reasoning="low",
        embed_model=EMBED_MODEL,
        judge_model=JUDGE_MODEL,
        judge_reasoning="medium",
        providers=[],
        rrf_k=60,
        floor=0.0,
        paraphrase_version="paraphrase-v1",
        parse_rate=CallRate(failed=0, total=38),
        embed_rate=CallRate(failed=0, total=50),
        prompt_versions={"parse": "parse-v1", "judge": "judge-v1"},
        labels=LABELS,
        degraded_calls=degraded,
        overall=slice_result("all"),
        slices=[slice_result("attribute", 12_345)],
    )


RATES = CallRates(
    parse=CallRate(failed=0, total=38),
    embed=CallRate(failed=0, total=50),
)


def query_result(
    query_id: str, ranked: list[str], relevant: dict[str, int], slice_name: str = "attribute"
) -> QueryResult:
    return QueryResult(
        query_id=query_id,
        slice=slice_name,
        trace_id=f"eval-run-{query_id}",
        ranked=ranked,
        relevant=relevant,
        latency_ms=100.0,
    )


def query_row(query_id: str, slice_name: str = "attribute", **fields: object) -> QueryRow:
    values: dict[str, object] = {
        "id": query_id,
        "slice": slice_name,
        "split": "dev",
        "query": f"query {query_id}",
        "relevant": {},
    }
    values.update(fields)
    return QueryRow.model_validate(values)


CATEGORIES = ("lamp", "sofa", "side-table", "rug")
COLOURS = ("black", "white", "grey", "beige", "brown")
MATERIALS = ("wood", "metal", "fabric", "leather")
SKIP_EVERY = 8
BRAND_COUNT = 24
PRODUCT_TOTAL = 80
OFF_CATALOG_TOTAL = 9


def abo_products() -> list[AboProduct]:
    products: list[AboProduct] = []
    for index in range(PRODUCT_TOTAL):
        if index % SKIP_EVERY == SKIP_EVERY - 1:
            continue
        products.append(
            AboProduct(
                id=f"00000000-0000-4000-8000-{index:012d}",
                source_id=f"B0Bish{index}",
                title=f"Bishwayan{index} Item",
                brand=f"Bish{index % BRAND_COUNT} Works",
                price_cents=2000 + index * 137,
                category=CATEGORIES[index % len(CATEGORIES)],
                colour=COLOURS[index // len(CATEGORIES) % len(COLOURS)],
                material=MATERIALS[index // (len(CATEGORIES) * len(COLOURS))],
            )
        )
    return products


def alt_images(products: list[AboProduct]) -> dict[str, list[str]]:
    alternatives: dict[str, list[str]] = {}
    for product in products:
        alternatives[product.source_id] = [
            f"{product.source_id}-alt-a",
            f"{product.source_id}-alt-b",
        ]
    return alternatives


def off_catalog_images() -> list[OffCatalogImage]:
    images: list[OffCatalogImage] = []
    for index in range(OFF_CATALOG_TOTAL):
        images.append(
            OffCatalogImage(f"B0Off{index}", f"offimg{index}", f"Bish{index} Garden Hose")
        )
    return images


def product_combos(products: list[AboProduct]) -> set[tuple[str, str, str]]:
    combos: set[tuple[str, str, str]] = set()
    for product in products:
        if product.category and product.colour and product.material:
            combos.add((product.category, product.colour, product.material))
    return combos


def catalog_product(product_id: str, title: str = "Bish1 Oak Lamp", **fields: object) -> Product:
    values: dict[str, object] = {
        "id": product_id,
        "source": "abo",
        "title": title,
        "brand": "Bishwayan2 Works",
        "price_cents": 12999,
        "inventory_count": 3,
        "image_url": "http://localhost:8000/images/lamp.webp",
        "category": "lamp",
        "colour": "black",
        "material": "metal",
        "style": None,
        "shape": None,
        "details": None,
        "description": "A short lamp description",
        "created_by": None,
        "visibility": "public",
        "created_at": "2026-12-12T00:00:00Z",
        "updated_at": "2026-12-12T00:00:00Z",
    }
    values.update(fields)
    return Product.model_validate(values)


class RecordingLlm(FakeLlm):
    def __init__(self, json_responses: dict[str, list[BaseModel | CerlumeError]]) -> None:
        super().__init__(json_responses=json_responses)
        self.requests: list[JsonRequest[Any]] = []

    async def complete_json[T: BaseModel](self, req: JsonRequest[T]) -> T:
        self.requests.append(req)
        return await super().complete_json(req)


def judged(*pairs: tuple[str, int]) -> JudgeOutput:
    grades: list[JudgeGrade] = []
    for candidate, grade in pairs:
        grades.append(JudgeGrade(candidate=candidate, grade=grade))
    return JudgeOutput(grades=grades)


async def lamp_ids(pool: asyncpg.Pool) -> list[str]:
    ids: list[str] = []
    for item in await seed_lamps(pool):
        ids.append(str(item))
    return ids
