import pytest

from app.search.price_text import price_only_query
from app.search.schemas import MAX_QUERY_CHARS


@pytest.mark.parametrize(
    ("text", "low", "high"),
    [
        ("lamp under $50", None, 5000),
        ("lamp below $50", None, 5000),
        ("lamp less than $50", None, 5000),
        ("lamp up to $50", None, 5000),
        ("lamp over $50", 5000, None),
        ("lamp above $50", 5000, None),
        ("lamp more than $50", 5000, None),
        ("lamp at least $50", 5000, None),
        ("LAMP UNDER $50", None, 5000),
        ("lamp between $20 and $50", 2000, 5000),
        ("lamp Between $50 and $20", 2000, 5000),
        ("lamp between 20 dollars and 50 dollars", 2000, 5000),
        ("lamp over $20 but under $50", 2000, 5000),
        ("sofa under $1,200", None, 120000),
        ("sofa under $1,200.50.", None, 120050),
        ("lamp under $49.99", None, 4999),
        ("lamp under $19.9", None, 1990),
        ("lamp over 1,200 dollars", 120000, None),
        ("lamp under 1 dollar", None, 100),
        ("lamp under $50, black", None, 5000),
        ("chair without arms under $200", None, 20000),
        ("lamp under $50 king size", None, 5000),
    ],
)
def test_reads_a_written_price(text: str, low: int | None, high: int | None) -> None:
    found = price_only_query(text)
    assert found is not None
    assert (found.price_min_cents, found.price_max_cents) == (low, high)
    assert found.text == text
    assert found.category is None


@pytest.mark.parametrize(
    "text",
    [
        "desk under 50 inches",
        "lamp",
        "lamp $50",
        "lamp 50 dollars",
        "desk between 20 and 50 inches",
        "lamp under $5k",
        "lamp under $1.999",
        "lamp under $1,20",
        "lamp under $99999999999",
        "lamp no more than $50",
        "lamp not over $50",
        "lamp nothing over $50",
        "hangover $50",
        "lamp not under $50",
        "I don't want to spend more than $200 on a sofa",
        "I don\u2019t want to spend more than $200 on a sofa",
        "sofa, can't spend more than $200",
        "sofa that isn't over $200",
        "nothing that costs over $200",
        "sofa never more than $200",
        "sofa without spending more than $200",
        "sofa no  more than $200",
        "sofa cannot go over $200",
        "sofa dont go over $200",
        "sofa cant go over $200",
        "sofa wont go over $200",
        "sofa under $2 500",
        "lamp under $1 000",
        "sofa under $2 thousand",
        "sofa under $2 grand",
        "sofa under $2 k",
        "sofa under $2 hundred",
    ],
)
def test_sets_no_price(text: str) -> None:
    assert price_only_query(text) is None


def test_keeps_surrounding_whitespace_in_the_search_text() -> None:
    text = "  lamp under $50 "
    found = price_only_query(text)
    assert found is not None
    assert found.text == text
    assert len(text) <= MAX_QUERY_CHARS
