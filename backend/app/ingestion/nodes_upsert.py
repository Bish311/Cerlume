from langgraph.config import get_stream_writer

from app.ingestion.nodes_finish import create_row, edit_row
from app.ingestion.nodes_shared import NodeUpdate, current_deps, emit
from app.ingestion.schemas import IngestState


async def upsert(state: IngestState) -> NodeUpdate:
    emit("upsert", "running")
    deps = current_deps()
    if state.mode == "edit_text":
        product_id = await edit_row(deps, state)
    else:
        product_id = await create_row(deps, state)
    emit("upsert", "done")
    get_stream_writer()(product_id)
    return NodeUpdate()
