from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

QuerySlice = Literal[
    "exact_brand", "attribute", "paraphrase", "price", "image", "image_text", "no_answer"
]
QuerySplit = Literal["dev", "test"]
SLICES: tuple[QuerySlice, ...] = (
    "exact_brand",
    "attribute",
    "paraphrase",
    "price",
    "image",
    "image_text",
    "no_answer",
)
IMAGE_SLICES: tuple[QuerySlice, ...] = ("image", "image_text")
SLICE_IMAGE: QuerySlice = "image"
SLICE_PARAPHRASE: QuerySlice = "paraphrase"
SLICE_IMAGE_TEXT: QuerySlice = "image_text"
SLICE_NO_ANSWER: QuerySlice = "no_answer"
ALL_LABEL = "all"
EVAL_SEED = 20261212
MIN_GRADE = 0
MAX_GRADE = 2


class QueryRow(BaseModel):
    id: str
    slice: QuerySlice
    split: QuerySplit
    query: str
    image_product_id: str | None = None
    image_id: str | None = None
    judged_text_sha: str | None = None
    relevant: dict[str, int] = Field(default_factory=dict)


class AboProduct(BaseModel):
    id: str
    source_id: str
    title: str
    brand: str | None
    price_cents: int
    category: str | None
    colour: str | None
    material: str | None


class TraceCost(BaseModel):
    cost_microusd: int
    failed_calls: int
    budget_stops: int = 0


class CallRate(BaseModel):
    failed: int
    total: int


class CallRates(BaseModel):
    parse: CallRate
    embed: CallRate


class QueryResult(BaseModel):
    query_id: str
    slice: str
    trace_id: str
    ranked: list[str]
    scores: list[float] = []
    image_only: bool = False
    relevant: dict[str, int]
    latency_ms: float
    cost_microusd: int = 0
    degraded_calls: int = 0


class MetricCi(BaseModel):
    mean: float
    low: float
    high: float


class SliceResult(BaseModel):
    slice: str
    queries: int
    scored: int
    recall: MetricCi
    ndcg: MetricCi
    mrr: MetricCi
    judged: float
    abstain_rate: float
    p50_ms: float
    p95_ms: float
    cost_per_1k_microusd: int


class EvalRun(BaseModel):
    run_id: str
    date: str
    commit: str
    config: str
    split: str
    cache: str
    replay: int | None
    live_model: str
    parser_reasoning: str
    embed_model: str
    judge_model: str
    judge_reasoning: str
    providers: list[str]
    rrf_k: int
    floor: float
    paraphrase_version: str
    parse_rate: CallRate
    embed_rate: CallRate
    prompt_versions: dict[str, str]
    labels: str
    degraded_calls: int
    overall: SliceResult
    slices: list[SliceResult]


class JudgeGrade(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate: str
    grade: int = Field(ge=MIN_GRADE, le=MAX_GRADE)


class JudgeOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grades: list[JudgeGrade]


class ParaphraseOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str


JUDGE_JSON_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["grades"],
    "properties": {
        "grades": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["candidate", "grade"],
                "properties": {
                    "candidate": {"type": "string"},
                    "grade": {"type": "integer", "enum": [MIN_GRADE, 1, MAX_GRADE]},
                },
            },
        }
    },
}
PARAPHRASE_JSON_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["text"],
    "properties": {"text": {"type": "string"}},
}
