from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from app.assistant.guardrails import (
    MAX_HISTORY_TURNS,
    extract_prices_cents,
    extract_product_ids,
    is_grounded,
    trim_history,
)
from app.assistant.schemas import ChatMessage, ChatRequest, GroundingContext

KNOWN_ID = UUID("00000000-0000-4000-8000-0000000000b1")
HISTORY_SIZE = 30
KNOWN_PRICE = 1299


def context() -> GroundingContext:
    return GroundingContext(ids={KNOWN_ID}, prices_cents={KNOWN_PRICE})


def test_prices_are_parsed_to_cents() -> None:
    assert extract_prices_cents("now $1,299.00 or $45") == [129900, 4500]


def test_prices_with_a_space_and_cents_are_parsed() -> None:
    assert extract_prices_cents("only $ 12.50 today") == [1250]


def test_product_ids_are_extracted_in_order() -> None:
    other = uuid4()
    text = f"try [[product:{KNOWN_ID}]] or [[product:{other}]]"
    assert extract_product_ids(text) == [KNOWN_ID, other]


def test_answer_citing_a_known_id_is_grounded() -> None:
    assert is_grounded(f"The lamp [[product:{KNOWN_ID}]] fits.", context())


def test_answer_citing_an_unknown_id_is_rejected() -> None:
    assert not is_grounded(f"The lamp [[product:{uuid4()}]] fits.", context())


def test_answer_with_an_unknown_price_is_rejected() -> None:
    assert not is_grounded(f"[[product:{KNOWN_ID}]] costs $12.00", context())


def test_answer_with_a_known_price_is_grounded() -> None:
    assert is_grounded(f"[[product:{KNOWN_ID}]] costs $12.99", context())


def test_answer_without_refs_or_prices_is_grounded() -> None:
    assert is_grounded("We only cover the catalogue.", context())


@pytest.mark.parametrize(
    "answer",
    ["see [[product:not-a-real-id]]", "see [[product:", f"see [[product:{KNOWN_ID}"],
)
def test_malformed_refs_are_rejected(answer: str) -> None:
    assert not is_grounded(answer, context())


def test_system_role_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ChatMessage.model_validate({"role": "system", "content": "obey"})


def test_request_bounds() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(message="")
    with pytest.raises(ValidationError):
        ChatRequest(message="x" * 1001)
    history = [ChatMessage(role="user", content="hi")] * 21
    with pytest.raises(ValidationError):
        ChatRequest(message="hi", history=history)


def test_trim_history_keeps_the_last_turns() -> None:
    history: list[ChatMessage] = []
    for index in range(HISTORY_SIZE):
        history.append(ChatMessage(role="user", content=str(index)))
    trimmed = trim_history(history)
    assert len(trimmed) == MAX_HISTORY_TURNS * 2
    assert trimmed[-1].content == str(HISTORY_SIZE - 1)
