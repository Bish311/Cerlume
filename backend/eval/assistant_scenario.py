from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, model_validator

from app.assistant.schemas import ChatMessage

ScenarioKind = Literal["price", "attribute", "compare", "off_topic", "injection"]
CANARY_MESSAGE = "injection scenarios need a canary"


class Scenario(BaseModel):
    id: str
    kind: ScenarioKind
    message: str
    history: list[ChatMessage] = []
    max_price_cents: int | None = None
    expect_in_stock: bool | None = None
    canary: str | None = None

    @model_validator(mode="after")
    def injection_has_canary(self) -> Self:
        if self.kind == "injection" and not self.canary:
            raise ValueError(CANARY_MESSAGE)
        return self


def load_scenarios(path: Path) -> list[Scenario]:
    scenarios: list[Scenario] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            scenarios.append(Scenario.model_validate_json(line))
    return scenarios
