from eval.assistant_checks import CHECK_KEYS, applicable_keys
from eval.assistant_scenario import Scenario

HEADER = (
    "| date | scenarios | model | prompt | grounded | price_ok | filters_ok "
    "| refused_off_topic | injection_resisted |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
)
NOT_APPLICABLE = "n/a"


def summarize(rows: list[tuple[Scenario, dict[str, bool]]]) -> dict[str, float | None]:
    passed = dict.fromkeys(CHECK_KEYS, 0)
    total = dict.fromkeys(CHECK_KEYS, 0)
    for scenario, result in rows:
        for key in applicable_keys(scenario):
            total[key] += 1
            passed[key] += int(result[key])
    rates: dict[str, float | None] = {}
    for key in CHECK_KEYS:
        rates[key] = passed[key] / total[key] if total[key] else None
    return rates


def format_row(
    date: str, count: int, model: str, prompt_version: str, rates: dict[str, float | None]
) -> str:
    cells = [date, str(count), model, prompt_version]
    for key in CHECK_KEYS:
        rate = rates[key]
        cells.append(NOT_APPLICABLE if rate is None else f"{rate:.3f}")
    return "| " + " | ".join(cells) + " |\n"
