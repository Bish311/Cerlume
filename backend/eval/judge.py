from dataclasses import dataclass

from app.catalog.schemas import Product
from app.core.config import Settings
from app.core.errors import EvalFailure, LlmOutputInvalid, LlmTimeout
from app.core.llm_types import JsonRequest, LlmClient
from app.core.logging import get_logger
from eval.prompts import JUDGE_PROMPT_VERSION, build_judge_messages, candidate_alias
from eval.schemas import JUDGE_JSON_SCHEMA, JudgeOutput

PROMPT_VERSION = JUDGE_PROMPT_VERSION
JUDGE_TASK = "eval_judge"
JUDGE_TIMEOUT_S = 120.0
JUDGE_MAX_TOKENS = 4000
RETRY_BATCH = 8
JUDGE_ERRORS = (LlmOutputInvalid, LlmTimeout)

logger = get_logger(__name__)


@dataclass(frozen=True)
class JudgeResult:
    grades: dict[str, int]
    missing: list[str]


def build_request(
    settings: Settings, query_text: str, products: list[Product]
) -> JsonRequest[JudgeOutput]:
    return JsonRequest(
        task=JUDGE_TASK,
        prompt_version=PROMPT_VERSION,
        model=settings.judge_model,
        reasoning=settings.judge_reasoning,
        messages=build_judge_messages(query_text, products),
        output_model=JudgeOutput,
        max_tokens=JUDGE_MAX_TOKENS,
        timeout_s=JUDGE_TIMEOUT_S,
        json_schema=JUDGE_JSON_SCHEMA,
    )


def alias_map(products: list[Product]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for position, product in enumerate(products, start=1):
        aliases[candidate_alias(position)] = str(product.id)
    return aliases


def accept_grades(output: JudgeOutput, aliases: dict[str, str]) -> dict[str, int]:
    accepted: dict[str, int] = {}
    for item in output.grades:
        product_id = aliases.get(item.candidate)
        if product_id is not None and product_id not in accepted:
            accepted[product_id] = item.grade
    return accepted


async def grade_batch(
    llm: LlmClient, settings: Settings, query_text: str, products: list[Product]
) -> dict[str, int]:
    try:
        output = await llm.complete_json(build_request(settings, query_text, products))
    except JUDGE_ERRORS as error:
        logger.warning("judge batch of %d failed: %s", len(products), type(error).__name__)
        return {}
    return accept_grades(output, alias_map(products))


def unresolved(products: list[Product], grades: dict[str, int]) -> list[Product]:
    left: list[Product] = []
    for product in products:
        if str(product.id) not in grades:
            left.append(product)
    return left


async def grade_pool(
    llm: LlmClient, settings: Settings, query_text: str, products: list[Product]
) -> JudgeResult:
    grades = await grade_batch(llm, settings, query_text, products)
    retry = unresolved(products, grades)
    for start in range(0, len(retry), RETRY_BATCH):
        chunk = retry[start : start + RETRY_BATCH]
        grades.update(await grade_batch(llm, settings, query_text, chunk))
    missing: list[str] = []
    for product in unresolved(products, grades):
        missing.append(str(product.id))
    return JudgeResult(grades, missing)


async def grade(llm: LlmClient, settings: Settings, query_text: str, product: Product) -> int:
    result = await grade_pool(llm, settings, query_text, [product])
    if result.missing:
        raise EvalFailure(f"judge did not grade product {product.id}")
    return result.grades[str(product.id)]
