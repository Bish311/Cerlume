from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import aclosing
from functools import cache
from typing import Protocol, cast
from uuid import UUID, uuid4

from langgraph.constants import END
from langgraph.graph.state import StateGraph

from app.core.deps import AppDeps
from app.core.detached import run_detached
from app.core.logging import trace_id_var
from app.ingestion.nodes import compress, dedupe, validate
from app.ingestion.nodes_enrich import enrich
from app.ingestion.nodes_finish import embed, require_product_id
from app.ingestion.nodes_shared import NodeUpdate
from app.ingestion.nodes_upsert import upsert
from app.ingestion.schemas import IngestInput, IngestMode, IngestState, StepEvent, StepName

EDIT_SKIPPED_STEPS: tuple[StepName, ...] = ("validate", "compress", "dedupe", "enrich")
SKIPPED_DETAIL = "not needed when editing text"
EDIT_MODE: IngestMode = "edit_text"


class CompiledGraph(Protocol):
    def astream(
        self, state: IngestState, *, context: AppDeps, stream_mode: str
    ) -> AsyncGenerator[object]: ...


class GraphBuilder(Protocol):
    def add_node(
        self, name: str, action: Callable[[IngestState], Awaitable[NodeUpdate]]
    ) -> object: ...

    def add_edge(self, start: str, end: str) -> object: ...

    def set_conditional_entry_point(
        self, route: Callable[[IngestState], str], targets: list[str]
    ) -> object: ...

    def compile(self) -> CompiledGraph: ...


def route_entry(state: IngestState) -> StepName:
    return "embed" if state.mode == EDIT_MODE else "validate"


@cache
def build_graph() -> CompiledGraph:
    graph = cast(GraphBuilder, StateGraph(IngestState, context_schema=AppDeps))
    graph.add_node("validate", validate)
    graph.add_node("compress", compress)
    graph.add_node("dedupe", dedupe)
    graph.add_node("enrich", enrich)
    graph.add_node("embed", embed)
    graph.add_node("upsert", upsert)
    graph.set_conditional_entry_point(route_entry, ["validate", "embed"])
    graph.add_edge("validate", "compress")
    graph.add_edge("compress", "dedupe")
    graph.add_edge("dedupe", "enrich")
    graph.add_edge("enrich", "embed")
    graph.add_edge("embed", "upsert")
    graph.add_edge("upsert", END)
    return graph.compile()


async def run_ingest(
    deps: AppDeps, data: IngestInput, mode: IngestMode
) -> AsyncGenerator[StepEvent | UUID]:
    if mode == EDIT_MODE:
        require_product_id(data)
    if not trace_id_var.get():
        trace_id_var.set(uuid4().hex)
    if mode == EDIT_MODE:
        for step in EDIT_SKIPPED_STEPS:
            yield StepEvent(step=step, status="skipped", detail=SKIPPED_DETAIL)
    state = IngestState(data=data, mode=mode)
    stream = build_graph().astream(state, context=deps, stream_mode="custom")
    async with aclosing(run_detached(stream)) as items:
        async for item in items:
            if isinstance(item, StepEvent | UUID):
                yield item
