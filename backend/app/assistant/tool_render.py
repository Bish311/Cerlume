from uuid import UUID

from pydantic import ValidationError

from app.assistant.schemas import ToolResult, ToolStatus
from app.catalog.schemas import Product
from app.core.prompt_text import escape_text

MAX_TEXT_CHARS = 300
ATTRIBUTE_FIELDS = ("brand", "category", "colour", "material", "style", "shape", "details")
NO_MATCH_MESSAGE = "no matching products"


def tagged(name: str, value: str) -> str:
    return f"<{name}>{escape_text(value[:MAX_TEXT_CHARS])}</{name}>"


def render_product(product: Product) -> str:
    stock = "in_stock" if product.inventory_count > 0 else "out_of_stock"
    parts = [f'<product id="{product.id}" price_cents="{product.price_cents}">']
    parts.append(tagged("title", product.title))
    parts.append(tagged("stock", stock))
    for name in ATTRIBUTE_FIELDS:
        value: str | None = getattr(product, name)
        if value:
            parts.append(tagged(name, value))
    if product.description:
        parts.append(tagged("description", product.description))
    parts.append("</product>")
    return "".join(parts)


def describe(error: ValidationError) -> str:
    problems: list[str] = []
    for problem in error.errors(include_url=False, include_context=False, include_input=False):
        parts: list[str] = []
        for part in problem["loc"]:
            parts.append(str(part))
        problems.append(f"{'.'.join(parts)}: {problem['msg']}")
    return "; ".join(problems)


def failure(tool: str, message: str, count: int | None = None) -> ToolResult:
    status = ToolStatus(tool=tool, result_count=count)
    return ToolResult(payload=message, ids=set(), prices_cents=set(), status=status)


def render_result(
    tool: str, products: list[Product], status: ToolStatus, note: str = ""
) -> ToolResult:
    ids: set[UUID] = set()
    prices: set[int] = set()
    blocks: list[str] = []
    for product in products:
        ids.add(product.id)
        prices.add(product.price_cents)
        blocks.append(render_product(product))
    if note:
        blocks.append(note)
    payload = "\n".join(blocks) if blocks else NO_MATCH_MESSAGE
    done = status.model_copy(update={"tool": tool, "result_count": len(products)})
    return ToolResult(payload=payload, ids=ids, prices_cents=prices, status=done)
