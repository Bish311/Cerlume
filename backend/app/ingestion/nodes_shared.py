from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.runtime import get_runtime

from app.core.deps import AppDeps
from app.ingestion.schemas import Attributes, StepEvent, StepName, StepStatus


class NodeUpdate(TypedDict, total=False):
    sha: str
    full_webp: bytes
    preview_webp: bytes
    attributes: Attributes
    embedding: list[float]


def emit(step: StepName, status: StepStatus, detail: str = "") -> None:
    get_stream_writer()(StepEvent(step=step, status=status, detail=detail))


def current_deps() -> AppDeps:
    return get_runtime(AppDeps).context
