from app.core.config import Settings
from app.core.errors import EvalFailure
from app.core.llm_types import JsonRequest, LlmClient
from app.core.text import NUL_CHARACTER
from app.search.schemas import MAX_QUERY_CHARS
from eval.prompts import PARAPHRASE_PROMPT_VERSION, build_paraphrase_messages
from eval.schemas import PARAPHRASE_JSON_SCHEMA, ParaphraseOutput

PARAPHRASE_TASK = "eval_paraphrase"
PARAPHRASE_TIMEOUT_S = 30.0
PARAPHRASE_MAX_TOKENS = 200
PARAPHRASE_REASONING = "low"


def build_request(settings: Settings, text: str) -> JsonRequest[ParaphraseOutput]:
    return JsonRequest(
        task=PARAPHRASE_TASK,
        prompt_version=PARAPHRASE_PROMPT_VERSION,
        model=settings.live_model,
        reasoning=PARAPHRASE_REASONING,
        messages=build_paraphrase_messages(text),
        output_model=ParaphraseOutput,
        max_tokens=PARAPHRASE_MAX_TOKENS,
        timeout_s=PARAPHRASE_TIMEOUT_S,
        json_schema=PARAPHRASE_JSON_SCHEMA,
    )


async def paraphrase(llm: LlmClient, settings: Settings, text: str) -> str:
    output = await llm.complete_json(build_request(settings, text))
    cleaned = output.text.replace(NUL_CHARACTER, "").strip()
    if not cleaned or len(cleaned) > MAX_QUERY_CHARS:
        raise EvalFailure(f"unusable paraphrase for {text!r}")
    if cleaned.lower() == text.lower():
        raise EvalFailure(f"paraphrase repeats the original query {text!r}")
    return cleaned
