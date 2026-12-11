from typing import Any

from langgraph.config import get_stream_writer

from app.ingestion.schemas import StepEvent, StepName, StepStatus

NodeUpdate = dict[str, Any]


def emit(step: StepName, status: StepStatus, detail: str = "") -> None:
    get_stream_writer()(StepEvent(step=step, status=status, detail=detail))
