from typing import Annotated, Literal, TypedDict
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.catalog.schemas import MAX_INT4
from app.core.llm_types import ToolCall
from app.search.schemas import MAX_QUERY_CHARS

MAX_MESSAGE_CHARS = 1000
MAX_HISTORY_ITEMS = 20
MAX_HISTORY_CHARS = 4000


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=MAX_HISTORY_CHARS)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    history: list[ChatMessage] = Field(default=[], max_length=MAX_HISTORY_ITEMS)


class GroundingContext(BaseModel):
    ids: set[UUID] = set()
    prices_cents: set[int] = set()


MIN_COMPARE_IDS = 2
MAX_COMPARE_IDS = 4

SearchQuery = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUERY_CHARS)
]


class ToolFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price_min_cents: int | None = Field(default=None, ge=0, le=MAX_INT4)
    price_max_cents: int | None = Field(default=None, ge=0, le=MAX_INT4)
    in_stock: bool | None = None


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: SearchQuery
    filters: ToolFilters = Field(default_factory=ToolFilters)


class ProductArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID


class CompareArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[UUID] = Field(min_length=MIN_COMPARE_IDS, max_length=MAX_COMPARE_IDS)


class ToolStatus(BaseModel):
    tool: str
    query: str | None = None
    price_max_cents: int | None = None
    result_count: int | None = None


class ToolResult(BaseModel):
    payload: str
    ids: set[UUID]
    prices_cents: set[int]
    status: ToolStatus


MAX_TOOL_CALLS = 4
CHAT_MAX_TOKENS = 600
CHAT_TIMEOUT_S = 20.0
SAFE_FALLBACK_REPLY = (
    "I couldn't find a reliable answer in this catalogue. Try searching for the product directly."
)

ChatEvent = tuple[Literal["status", "answer"], dict[str, object]]


class ChatState(BaseModel):
    messages: list[dict[str, object]]
    ctx: GroundingContext = GroundingContext()
    pending: list[ToolCall] = []
    executed: int = 0
    candidate: str = ""
    retried: bool = False
    done: bool = False


class ChatUpdate(TypedDict, total=False):
    messages: list[dict[str, object]]
    ctx: GroundingContext
    pending: list[ToolCall]
    executed: int
    candidate: str
    retried: bool
    done: bool
