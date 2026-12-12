from collections.abc import Sequence

from app.search.schemas import FilterField, FilterPlan, ParsedQuery, SearchFilters, SoftField


def first[T](preferred: T | None, fallback: T | None) -> T | None:
    return preferred if preferred is not None else fallback


def parsed_unless_explicit[T](explicit: T | None, parsed: T | None) -> T | None:
    return None if explicit is not None else parsed


def without_cleared(guess: ParsedQuery, cleared: Sequence[FilterField]) -> ParsedQuery:
    updates: dict[str, None] = {}
    for name in cleared:
        updates[name] = None
    return guess.model_copy(update=updates)


def plan_filters(
    explicit: SearchFilters, parsed: ParsedQuery | None, cleared: Sequence[FilterField] = ()
) -> FilterPlan:
    guess = without_cleared(parsed if parsed is not None else ParsedQuery(text=""), cleared)
    explicit_price = explicit.price_min_cents is not None or explicit.price_max_cents is not None
    hard = SearchFilters(
        category=explicit.category,
        colour=explicit.colour,
        material=explicit.material,
        style=explicit.style,
        shape=explicit.shape,
        price_min_cents=explicit.price_min_cents if explicit_price else guess.price_min_cents,
        price_max_cents=explicit.price_max_cents if explicit_price else guess.price_max_cents,
        in_stock=first(explicit.in_stock, guess.in_stock),
    )
    soft = SearchFilters(
        category=parsed_unless_explicit(explicit.category, guess.category),
        colour=parsed_unless_explicit(explicit.colour, guess.colour),
        material=parsed_unless_explicit(explicit.material, guess.material),
        style=parsed_unless_explicit(explicit.style, guess.style),
        shape=parsed_unless_explicit(explicit.shape, guess.shape),
    )
    return FilterPlan(hard=hard, soft=soft)


def drop_soft(plan: FilterPlan, field: SoftField) -> FilterPlan:
    return plan.model_copy(update={"soft": plan.soft.model_copy(update={field: None})})


def merged(plan: FilterPlan) -> SearchFilters:
    return SearchFilters(
        category=first(plan.hard.category, plan.soft.category),
        colour=first(plan.hard.colour, plan.soft.colour),
        material=first(plan.hard.material, plan.soft.material),
        style=first(plan.hard.style, plan.soft.style),
        shape=first(plan.hard.shape, plan.soft.shape),
        price_min_cents=first(plan.hard.price_min_cents, plan.soft.price_min_cents),
        price_max_cents=first(plan.hard.price_max_cents, plan.soft.price_max_cents),
        in_stock=first(plan.hard.in_stock, plan.soft.in_stock),
    )
