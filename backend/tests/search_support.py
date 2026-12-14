import asyncio
from typing import Any
from uuid import UUID

import asyncpg
from httpx import Response
from pydantic import BaseModel

from app.core.errors import CerlumeError
from app.core.llm_types import JsonRequest
from app.core.logging import trace_id_var
from app.search.query_parser import PARSER_TASK
from app.search.schemas import ParsedQueryWire
from tests.api_support import PNG_TYPE, Api
from tests.db import insert_fixture_product
from tests.fakes import FakeLlm

SEARCH_PATH = "/api/search"
LAMP_TITLES = (
    "Bish1 Oak Lamp",
    "Bishwayan2 Brass Lamp",
    "Bish3 Linen Lamp",
    "Bishwayan4 Ceramic Lamp",
    "Bish5 Glass Lamp",
    "Bishwayan6 Slate Lamp",
)
BLACK_INDEX = 1
UNSET = {
    "category": None,
    "colour": None,
    "material": None,
    "style": None,
    "shape": None,
    "price_min_cents": None,
    "price_max_cents": None,
    "in_stock": None,
}


def wire(text: str = "lamp", **fields: str | int | bool | None) -> ParsedQueryWire:
    return ParsedQueryWire.model_validate({**UNSET, "text": text, **fields})


def parse_script(*outcomes: ParsedQueryWire | CerlumeError) -> FakeLlm:
    return FakeLlm(json_responses={PARSER_TASK: list(outcomes)})


async def seed_lamps(pool: asyncpg.Pool) -> list[UUID]:
    ids: list[UUID] = []
    for index, title in enumerate(LAMP_TITLES):
        colour = "black" if index == BLACK_INDEX else "brown"
        ids.append(
            await insert_fixture_product(
                pool,
                title=title,
                colour=colour,
                category="lamp",
                image_key=f"lamp-{index}.webp",
                image_url=f"http://localhost:8000/images/lamp-{index}.webp",
            )
        )
    return ids


async def post_search(
    api: Api,
    data: dict[str, str],
    image: bytes | None = None,
    content_type: str = PNG_TYPE,
    headers: dict[str, str] | None = None,
) -> Response:
    if image is None:
        return await api.client.post(SEARCH_PATH, data=data, headers=headers)
    files = {"image": ("query.png", image, content_type)}
    return await api.client.post(SEARCH_PATH, data=data, files=files, headers=headers)


def hit_ids(body: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    for hit in body["hits"]:
        ids.append(hit["product"]["id"])
    return ids


class EmbedFailLlm(FakeLlm):
    def __init__(self, error: CerlumeError) -> None:
        super().__init__()
        self.error = error

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        self.calls.append("embed")
        raise self.error


class SlowEmbedLlm(FakeLlm):
    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        await asyncio.Event().wait()
        return await super().embed(text, image_webp)


class TraceLlm(FakeLlm):
    def __init__(self, json_responses: dict[str, list[BaseModel | CerlumeError]]) -> None:
        super().__init__(json_responses=json_responses)
        self.traces: list[str] = []

    async def complete_json[T: BaseModel](self, req: JsonRequest[T]) -> T:
        self.traces.append(trace_id_var.get())
        return await super().complete_json(req)

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        self.traces.append(trace_id_var.get())
        return await super().embed(text, image_webp)
