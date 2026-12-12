import pytest
from pydantic import ValidationError

from app.search.filters import merged, plan_filters, without_soft
from app.search.schemas import FilterPlan, ParsedQuery, SearchFilters, SearchRequest

EXPLICIT_PRICE_MAX = 9000
PARSED_PRICE_MAX = 5000
PARSED_PRICE_MIN = 1000
TOO_LONG_QUERY = "a" * 301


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
    explicit = SearchFilters(price_max_cents=PARSED_PRICE_MIN)
    plan = plan_filters(explicit, parsed(price_min_cents=PARSED_PRICE_MAX))
    assert plan.hard.price_min_cents is None
    assert plan.hard.price_max_cents == PARSED_PRICE_MIN


def test_parsed_in_stock_goes_to_hard() -> None:
    plan = plan_filters(SearchFilters(), parsed(in_stock=True))
    assert plan.hard.in_stock is True
    assert plan.soft.in_stock is None


def test_explicit_in_stock_wins_over_parsed() -> None:
    plan = plan_filters(SearchFilters(in_stock=False), parsed(in_stock=True))
    assert plan.hard.in_stock is False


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


def test_without_soft_is_hard_only() -> None:
    plan = plan_filters(SearchFilters(colour="black"), parsed(material="wood"))
    assert without_soft(plan) == plan.hard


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
        SearchFilters(price_min_cents=PARSED_PRICE_MAX, price_max_cents=PARSED_PRICE_MIN)


def test_unknown_filter_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SearchFilters.model_validate({"colour": "black", "brand": "x"})


def test_search_request_defaults() -> None:
    request = SearchRequest()
    assert request.config == "hybrid_parser"
    assert request.filters == SearchFilters()


def test_search_request_rejects_long_text() -> None:
    with pytest.raises(ValidationError):
        SearchRequest(text=TOO_LONG_QUERY)
