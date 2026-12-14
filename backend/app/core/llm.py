import asyncio
from collections.abc import Callable
from datetime import date
from typing import cast

import asyncpg
import httpx2
import openai
from openai.types.chat import ChatCompletion, ChatCompletionMessageParam, ChatCompletionToolParam
from openai.types.shared_params import ResponseFormatJSONSchema
from pydantic import BaseModel

from app.core import llm_wire as wire
from app.core.clock import utc_today
from app.core.config import Settings
from app.core.errors import CerlumeError, LlmTimeout, LlmUnavailable
from app.core.llm_log import CallLog
from app.core.llm_retry import BACKOFF_BASE_S, MAX_RETRIES, Send, Sleep, retrying
from app.core.llm_types import CallSpec, JsonRequest, ToolRequest, ToolTurn

RATE_LIMITED_STATUS = 429
SERVER_ERROR_STATUS = 500
EMBED_TASK = "embed"
EMBED_PROMPT_VERSION = "embed-v1"
EMBED_TIMEOUT_S = 30.0

__all__ = ["BACKOFF_BASE_S", "MAX_RETRIES", "OpenRouterLlm"]


def classify(error: openai.APIError) -> tuple[CerlumeError, bool]:
    if isinstance(error, openai.APITimeoutError):
        return LlmTimeout(str(error)), True
    if isinstance(error, openai.APIStatusError):
        status = error.status_code
        retryable = status == RATE_LIMITED_STATUS or status >= SERVER_ERROR_STATUS
        return LlmUnavailable(f"{status}: {error.message}"), retryable
    return LlmUnavailable(str(error)), isinstance(error, openai.APIConnectionError)


class OpenRouterLlm:
    def __init__(
        self,
        settings: Settings,
        pool: asyncpg.Pool,
        http_client: httpx2.AsyncClient | None = None,
        sleep: Sleep = asyncio.sleep,
        today: Callable[[], date] = utc_today,
    ) -> None:
        self._settings = settings
        self._sleep = sleep
        self._log = CallLog(pool, settings.daily_budget_microusd, settings.reserve_microusd, today)
        self._client = openai.AsyncOpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
            http_client=http_client,
            max_retries=0,
        )

    async def aclose(self) -> None:
        await self._client.close()

    async def complete_json[T: BaseModel](self, req: JsonRequest[T]) -> T:
        fmt = wire.json_schema_format(req.output_model, req.json_schema)
        schema = cast(ResponseFormatJSONSchema, fmt)

        async def send() -> BaseModel:
            return await self._chat(req, response_format=schema)

        def parse(payload: dict[str, object]) -> T:
            return wire.parse_json(req.output_model, payload)

        return await self._log.run(req, self._retrying(send), parse)

    async def chat_with_tools(self, req: ToolRequest) -> ToolTurn:
        tools = cast(list[ChatCompletionToolParam], req.tools)

        async def send() -> BaseModel:
            return await self._chat(req, tools=tools)

        return await self._log.run(req, self._retrying(send), wire.parse_tool_turn)

    async def embed(self, text: str, image_webp: bytes | None) -> list[float]:
        spec = CallSpec(
            task=EMBED_TASK, prompt_version=EMBED_PROMPT_VERSION, model=self._settings.embed_model
        )

        async def send() -> BaseModel:
            return await self._client.embeddings.create(
                model=spec.model,
                dimensions=self._settings.embed_dim,
                input=text,
                encoding_format="float",
                timeout=EMBED_TIMEOUT_S,
                extra_body=wire.embed_input_override(text, image_webp),
            )

        def parse(payload: dict[str, object]) -> list[float]:
            return wire.parse_embedding(payload, self._settings.embed_dim)

        return await self._log.run(spec, self._retrying(send), parse)

    async def _chat[T: BaseModel](
        self,
        req: JsonRequest[T] | ToolRequest,
        response_format: ResponseFormatJSONSchema | openai.Omit = openai.omit,
        tools: list[ChatCompletionToolParam] | openai.Omit = openai.omit,
    ) -> ChatCompletion:
        return await self._client.chat.completions.create(
            model=req.model,
            messages=cast(list[ChatCompletionMessageParam], req.messages),
            max_tokens=req.max_tokens,
            timeout=req.timeout_s,
            response_format=response_format,
            tools=tools,
            extra_body=wire.build_extra_body(req.reasoning, self._settings.provider_order),
        )

    def _retrying(self, send: Send) -> Send:
        return retrying(send, self._sleep, openai.APIError, classify)
