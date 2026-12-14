from app.core.deps import AppDeps
from app.core.errors import (
    EnrichUnavailable,
    LlmOutputInvalid,
    LlmTimeout,
    NotAProduct,
    UnsafeImage,
)
from app.core.llm_types import JsonRequest
from app.ingestion.nodes_shared import NodeUpdate, current_deps, emit
from app.ingestion.prompts import PROMPT_VERSION, build_enrich_messages
from app.ingestion.schemas import Attributes, Enrichment, IngestState, enrichment_json_schema
from app.ingestion.vocab import OTHER, VOCAB, VocabField, map_to_vocab

ENRICH_TASK = "enrich"
ENRICH_MAX_TOKENS = 700
ENRICH_TIMEOUT_S = 60.0
NOT_A_PRODUCT_MESSAGE = "the image does not show a purchasable product"
UNSAFE_MESSAGE = "the image was rejected by the safety check"
UNAVAILABLE_MESSAGE = "the product check could not run, try again later"


def build_request(deps: AppDeps, state: IngestState) -> JsonRequest[Enrichment]:
    data = state.data
    return JsonRequest(
        task=ENRICH_TASK,
        prompt_version=PROMPT_VERSION,
        model=deps.settings.live_model,
        reasoning=deps.settings.enrich_reasoning,
        messages=build_enrich_messages(state.preview_webp, data.title, data.brand, data.known),
        output_model=Enrichment,
        max_tokens=ENRICH_MAX_TOKENS,
        timeout_s=ENRICH_TIMEOUT_S,
        json_schema=enrichment_json_schema(),
    )


def merge(enrichment: Enrichment, known: dict[str, str]) -> Attributes:
    values: dict[str, str] = {}
    fields: list[VocabField] = list(VOCAB)
    for field in fields:
        supplied = map_to_vocab(field, known.get(field))
        values[field] = (
            supplied if supplied != OTHER else map_to_vocab(field, getattr(enrichment, field))
        )
    values["details"] = known.get("details", enrichment.details)
    values["description"] = known.get("description", enrichment.description)
    return Attributes.model_validate(values)


async def enrich(state: IngestState) -> NodeUpdate:
    emit("enrich", "running")
    deps = current_deps()
    try:
        enrichment = await deps.llm.complete_json(build_request(deps, state))
    except (LlmOutputInvalid, LlmTimeout) as error:
        raise EnrichUnavailable(UNAVAILABLE_MESSAGE) from error
    if not enrichment.is_safe:
        raise UnsafeImage(UNSAFE_MESSAGE)
    if not enrichment.is_product:
        raise NotAProduct(NOT_A_PRODUCT_MESSAGE)
    emit("enrich", "done")
    return {"attributes": merge(enrichment, state.data.known)}
