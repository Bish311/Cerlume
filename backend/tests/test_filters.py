import pytest
from pydantic import ValidationError

from app.search.filters import drop_soft, merged, plan_filters
from app.search.schemas import (
    MAX_QUERY_CHARS,
    MAX_SESSION_ID_CHARS,
    FilterField,
    FilterPlan,
    ParsedQuery,
    SearchFilters,
    SearchRequest,
)

EXPLICIT_PRICE_MAX = 9000
PARSED_PRICE_MAX = 5000
PARSED_PRICE_MIN = 1000
EXPLICIT_LOW_MAX = 1000
PARSED_HIGH_MIN = 5000
INVERTED_MIN = 5000
INVERTED_MAX = 1000
TOO_LONG_QUERY = "a" * (MAX_QUERY_CHARS + 1)
LONGEST_QUERY = "a" * MAX_QUERY_CHARS
TOO_LONG_SESSION_ID = "s" * (MAX_SESSION_ID_CHARS + 1)
LONGEST_SESSION_ID = "s" * MAX_SESSION_ID_CHARS


def parsed(**fields: str | int | bool | None) -> ParsedQuery:
    return ParsedQuery.model_validate({"text": "query", **fields})


def test_explicit_colour_wins_over_parsed_colour() -> None:
    plan = plan_filters(SearchFilters(colour="black"), parsed(colour="white"))
    assert plan.hard.colour == "black"
    assert plan.soft.colour is None


def test_parsed_price_max_goes_to_hard() -> None:
    plan = plan_filters(SearchFilters(), parsed(price_max_cents=PARSED_PRICE_MAX))
    assert plan.hard.price_max_cents == PARSED_PRICE_MAX
    assert plan.soft.price_max_cents is None


def test_parsed_material_goes_to_soft() -> None:
    plan = plan_filters(SearchFilters(), parsed(material="wood"))
    assert plan.soft.material == "wood"
    assert plan.hard.material is None


def test_explicit_price_wins_over_parsed_price() -> None:
    explicit = SearchFilters(price_max_cents=EXPLICIT_PRICE_MAX)
    plan = plan_filters(
        explicit, parsed(price_max_cents=PARSED_PRICE_MAX, price_min_cents=PARSED_PRICE_MIN)
    )
    assert plan.hard.price_max_cents == EXPLICIT_PRICE_MAX
    assert plan.hard.price_min_cents is None


def test_explicit_price_never_inverts_with_parsed_bound() -> None:
    explicit = SearchFilters(price_max_cents=EXPLICIT_LOW_MAX)
    plan = plan_filters(explicit, parsed(price_min_cents=PARSED_HIGH_MIN))
    assert plan.hard.price_min_cents is None
    assert plan.hard.price_max_cents == EXPLICIT_LOW_MAX


def test_parsed_in_stock_goes_to_hard() -> None:
    plan = plan_filters(SearchFilters(), parsed(in_stock=True))
    assert plan.hard.in_stock is True
    assert plan.soft.in_stock is None


def test_explicit_in_stock_wins_over_parsed() -> None:
    plan = plan_filters(SearchFilters(in_stock=False), parsed(in_stock=True))
    assert plan.hard.in_stock is False


def test_parsed_style_and_shape_go_to_soft() -> None:
    plan = plan_filters(SearchFilters(), parsed(style="modern", shape="round"))
    assert plan.soft.style == "modern"
    assert plan.soft.shape == "round"
    assert plan.hard.style is None
    assert plan.hard.shape is None


def test_parsed_category_goes_to_soft() -> None:
    plan = plan_filters(SearchFilters(), parsed(category="sofa"))
    assert plan.soft.category == "sofa"
    assert plan.hard.category is None


def test_nothing_set_gives_empty_plan() -> None:
    plan = plan_filters(SearchFilters(), parsed())
    assert plan == FilterPlan(hard=SearchFilters(), soft=SearchFilters())


def test_missing_parsed_query_keeps_explicit_only() -> None:
    plan = plan_filters(SearchFilters(shape="round"), None)
    assert plan.hard.shape == "round"
    assert plan.soft == SearchFilters()


def test_drop_soft_clears_only_that_field() -> None:
    plan = plan_filters(SearchFilters(), parsed(colour="black", style="modern"))
    result = drop_soft(plan, "style")
    assert result.soft.style is None
    assert result.soft.colour == "black"
    assert result.hard == plan.hard
    assert plan.soft.style == "modern"


def test_drop_soft_leaves_hard_values_alone() -> None:
    plan = plan_filters(SearchFilters(colour="black"), parsed(style="modern"))
    assert drop_soft(plan, "colour") == plan


def test_cleared_soft_field_is_dropped() -> None:
    plan = plan_filters(SearchFilters(), parsed(colour="black", style="modern"), ["colour"])
    assert plan.soft.colour is None
    assert plan.soft.style == "modern"
    assert merged(plan).colour is None


@pytest.mark.parametrize("field", ["price_min_cents", "price_max_cents"])
def test_cleared_price_bound_is_dropped_from_hard(field: FilterField) -> None:
    both = parsed(price_min_cents=PARSED_PRICE_MIN, price_max_cents=PARSED_PRICE_MAX)
    plan = plan_filters(SearchFilters(), both, [field])
    other = "price_max_cents" if field == "price_min_cents" else "price_min_cents"
    assert getattr(plan.hard, field) is None
    assert getattr(plan.hard, other) is not None


def test_cleared_in_stock_is_dropped() -> None:
    plan = plan_filters(SearchFilters(), parsed(in_stock=True), ["in_stock"])
    assert plan.hard.in_stock is None


def test_cleared_does_not_drop_explicit_values() -> None:
    plan = plan_filters(SearchFilters(colour="black"), parsed(colour="white"), ["colour"])
    assert plan.hard.colour == "black"
    assert plan.soft.colour is None


def test_empty_cleared_changes_nothing() -> None:
    guess = parsed(colour="black", price_max_cents=PARSED_PRICE_MAX)
    assert plan_filters(SearchFilters(), guess, []) == plan_filters(SearchFilters(), guess)


def test_search_request_cleared_defaults_empty_and_rejects_unknown() -> None:
    assert SearchRequest(text=LONGEST_QUERY).cleared == []
    assert SearchRequest(text=LONGEST_QUERY, cleared=["colour"]).cleared == ["colour"]
    with pytest.raises(ValidationError):
        SearchRequest.model_validate({"text": "a", "cleared": ["brand"]})


def test_merged_contains_hard_and_soft() -> None:
    plan = plan_filters(
        SearchFilters(colour="black"), parsed(material="wood", price_max_cents=PARSED_PRICE_MAX)
    )
    result = merged(plan)
    assert result.colour == "black"
    assert result.material == "wood"
    assert result.price_max_cents == PARSED_PRICE_MAX


def test_merged_prefers_hard_on_collision() -> None:
    plan = FilterPlan(hard=SearchFilters(colour="black"), soft=SearchFilters(colour="white"))
    assert merged(plan).colour == "black"


def test_vocab_rejects_unknown_value() -> None:
    with pytest.raises(ValidationError):
        SearchFilters(colour="purple-ish")


def test_negative_price_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SearchFilters(price_min_cents=-1)


def test_inverted_price_bounds_are_rejected() -> None:
    with pytest.raises(ValidationError):
        SearchFilters(price_min_cents=INVERTED_MIN, price_max_cents=INVERTED_MAX)


def test_unknown_filter_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SearchFilters.model_validate({"colour": "black", "brand": "x"})


def test_search_request_defaults() -> None:
    request = SearchRequest(text=LONGEST_QUERY)
    assert request.config == "hybrid_parser"
    assert request.filters == SearchFilters()


def test_search_request_rejects_long_text() -> None:
    with pytest.raises(ValidationError):
        SearchRequest(text=TOO_LONG_QUERY)


def test_search_request_accepts_longest_text() -> None:
    assert SearchRequest(text=LONGEST_QUERY).text == LONGEST_QUERY


def test_search_request_rejects_long_session_id() -> None:
    with pytest.raises(ValidationError):
        SearchRequest(text=LONGEST_QUERY, session_id=TOO_LONG_SESSION_ID)


def test_search_request_accepts_longest_session_id() -> None:
    assert (
        SearchRequest(text=LONGEST_QUERY, session_id=LONGEST_SESSION_ID).session_id
        == LONGEST_SESSION_ID
    )


def test_search_request_needs_text_or_image() -> None:
    with pytest.raises(ValidationError):
        SearchRequest()
    assert SearchRequest(text=LONGEST_QUERY).image is None
    assert SearchRequest(image=b"x").text is None
