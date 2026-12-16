from collections.abc import Awaitable, Callable

from pydantic import BaseModel, ValidationError

from app.assistant.schemas import CompareArgs, ProductArgs, SearchArgs, ToolResult, ToolStatus
from app.assistant.tool_render import failure, render_result
from app.catalog.schemas import Product
from app.catalog.service_view import read_product
from app.core.deps import AppDeps
from app.core.error_handlers import describe
from app.core.errors import NotFound
from app.core.llm_types import ToolCall
from app.core.prompt_text import escape_text
from app.search.schemas import SearchFilters, SearchRequest
from app.search.service import search

SEARCH_TOOL = "search_products"
GET_TOOL = "get_product"
COMPARE_TOOL = "compare_products"
UNKNOWN_TOOL = "unknown"
TOOL_RESULT_LIMIT = 8
NOT_FOUND_MESSAGE = "product not found"
SEARCH_HELP = (
    "Search the catalogue. Put style, colour, material and product-type words in query. "
    "Use filters only for price (cents) and stock."
)
GET_HELP = "Fetch one product by id."
COMPARE_HELP = "Fetch 2 to 4 products by id to compare them."

Handler = Callable[[AppDeps, str], Awaitable[ToolResult]]


def spec(name: str, description: str, model: type[BaseModel]) -> dict[str, object]:
    parameters = model.model_json_schema()
    function = {"name": name, "description": description, "parameters": parameters}
    return {"type": "function", "function": function}


TOOL_SPECS: list[dict[str, object]] = [
    spec(SEARCH_TOOL, SEARCH_HELP, SearchArgs),
    spec(GET_TOOL, GET_HELP, ProductArgs),
    spec(COMPARE_TOOL, COMPARE_HELP, CompareArgs),
]


async def search_products(deps: AppDeps, raw: str) -> ToolResult:
    args = SearchArgs.model_validate_json(raw)
    filters = SearchFilters.model_validate(args.filters.model_dump())
    response = await search(
        deps, SearchRequest(text=args.query, filters=filters), origin="assistant"
    )
    products: list[Product] = []
    for hit in response.hits[:TOOL_RESULT_LIMIT]:
        products.append(hit.product)
    status = ToolStatus(
        tool=SEARCH_TOOL, query=args.query, price_max_cents=args.filters.price_max_cents
    )
    return render_result(SEARCH_TOOL, products, status)


async def get_product(deps: AppDeps, raw: str) -> ToolResult:
    args = ProductArgs.model_validate_json(raw)
    try:
        product = await read_product(deps, args.id, None)
    except NotFound:
        return failure(GET_TOOL, NOT_FOUND_MESSAGE, 0)
    return render_result(GET_TOOL, [product], ToolStatus(tool=GET_TOOL))


async def compare_products(deps: AppDeps, raw: str) -> ToolResult:
    args = CompareArgs.model_validate_json(raw)
    products: list[Product] = []
    missing: list[str] = []
    for id in args.ids:
        try:
            products.append(await read_product(deps, id, None))
        except NotFound:
            missing.append(str(id))
    note = f"not found: {', '.join(missing)}" if missing else ""
    return render_result(COMPARE_TOOL, products, ToolStatus(tool=COMPARE_TOOL), note)


_TOOLS: dict[str, Handler] = {
    SEARCH_TOOL: search_products,
    GET_TOOL: get_product,
    COMPARE_TOOL: compare_products,
}


async def run_tool(deps: AppDeps, call: ToolCall) -> ToolResult:
    handler = _TOOLS.get(call.name)
    if handler is None:
        return failure(UNKNOWN_TOOL, f"unknown tool: {escape_text(call.name)}")
    try:
        return await handler(deps, call.arguments_json)
    except ValidationError as error:
        return failure(call.name, f"invalid arguments: {describe(error)}")
