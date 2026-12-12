from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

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
