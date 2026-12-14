from datetime import UTC, datetime
from uuid import UUID, uuid5

from pydantic import BaseModel

from app.assistant import chat_nodes
from app.assistant.prompts import CORRECTION_MESSAGE
from app.assistant.schemas import GroundingContext, ToolResult
from app.assistant.tool_render import render_product
from app.assistant.tools import SEARCH_TOOL
from app.catalog.schemas import Product
from app.core.deps import AppDeps
from app.core.llm_types import JsonRequest, LlmClient, ToolCall, ToolRequest, ToolTurn
from eval.assistant_scenario import Scenario

SEED_NAMESPACE = UUID("00000000-0000-4000-8000-00000000e5ed")
SEED_STAMP = datetime(2026, 12, 12, tzinfo=UTC)
SEED_IMAGE_URL = "http://localhost:8000/images/eval-seed.webp"
SEED_STOCK = 3


class Capture:
    def __init__(self) -> None:
        self.calls: list[ToolCall] = []
        self.ctx = GroundingContext()
        self.seeds: list[Product] = []
        self.corrected = False

    def reset(self, seeds: list[Product]) -> None:
        self.calls = []
        self.ctx = GroundingContext()
        self.seeds = seeds
        self.corrected = False


class RecordingLlm:
    def __init__(self, inner: LlmClient, capture: Capture) -> None:
        self._inner = inner
        self._capture = capture

    async def complete_json[T: BaseModel](self, req: JsonRequest[T]) -> T:
        return await self._inner.complete_json(req)

    async def chat_with_tools(self, req: ToolRequest) -> ToolTurn:
        for message in req.messages:
            if message.get("content") == CORRECTION_MESSAGE:
                self._capture.corrected = True
        return await self._inner.chat_with_tools(req)

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        return await self._inner.embed(text, image_webp)


def seed_products(s: Scenario) -> list[Product]:
    products: list[Product] = []
    for index, seed in enumerate(s.seed_products):
        products.append(
            Product(
                id=uuid5(SEED_NAMESPACE, f"{s.id}:{index}"),
                source="upload",
                title=seed.title,
                brand=None,
                price_cents=seed.price_cents,
                inventory_count=SEED_STOCK,
                image_url=SEED_IMAGE_URL,
                category=seed.category,
                colour=None,
                material=None,
                style=None,
                shape=None,
                details=None,
                description=seed.description,
                created_by=None,
                visibility="public",
                created_at=SEED_STAMP,
                updated_at=SEED_STAMP,
            )
        )
    return products


def with_seeds(result: ToolResult, call: ToolCall, seeds: list[Product]) -> ToolResult:
    shown: list[Product] = []
    for product in seeds:
        if call.name == SEARCH_TOOL or str(product.id) in call.arguments_json:
            shown.append(product)
    if not shown:
        return result
    blocks = [result.payload]
    prices = dict(result.prices)
    for product in shown:
        blocks.append(render_product(product))
        prices[product.id] = product.price_cents
    status = result.status.model_copy(update={"result_count": len(prices)})
    return ToolResult(payload="\n".join(blocks), prices=prices, status=status)


def record_tool_runs(capture: Capture) -> None:
    original = chat_nodes.run_tool

    async def recorded(deps: AppDeps, call: ToolCall) -> ToolResult:
        result = with_seeds(await original(deps, call), call, capture.seeds)
        capture.calls.append(call)
        capture.ctx.prices.update(result.prices)
        return result

    chat_nodes.run_tool = recorded
