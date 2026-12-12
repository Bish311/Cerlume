from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.assistant.schemas import ChatRequest
from app.assistant.service import chat_events
from app.core.budget import ensure_budget
from app.core.deps import AppDeps, get_deps
from app.core.ratelimit import rate_limit
from app.core.sse import sse_response

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=None, dependencies=[Depends(rate_limit("chat"))])
async def chat(deps: Annotated[AppDeps, Depends(get_deps)], req: ChatRequest) -> StreamingResponse:
    await ensure_budget(deps)
    return sse_response(chat_events(deps, req))
