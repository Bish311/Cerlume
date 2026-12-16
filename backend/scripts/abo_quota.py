from collections.abc import Iterable

from scripts.abo_listings import AboItem
from scripts.abo_quota_table import quota_types
from scripts.abo_select import group_by_type, next_fresh


def largest_first(quotas: dict[str, int]) -> list[str]:
    return sorted(quotas, key=quotas.__getitem__, reverse=True)


def take(
    pool: dict[str, list[AboItem]],
    cursors: dict[str, int],
    kind: str,
    count: int,
    images: set[str],
) -> list[AboItem]:
    taken: list[AboItem] = []
    while len(taken) < count:
        item, cursors[kind] = next_fresh(pool.get(kind, []), cursors[kind], images)
        if item is None:
            break
        taken.append(item)
        images.add(item.main_image_id)
    return taken


def drop_reserved(pool: dict[str, list[AboItem]], reserved: set[str]) -> dict[str, list[AboItem]]:
    kept: dict[str, list[AboItem]] = {}
    for kind, items in pool.items():
        kept[kind] = []
        for item in items:
            if item.item_id not in reserved:
                kept[kind].append(item)
    return kept


def select_quota(
    lines: Iterable[str], groups: dict[str, dict[str, int]], reserved: set[str] | None = None
) -> list[AboItem]:
    blocked = reserved or set()
    pool = drop_reserved(group_by_type(lines, quota_types(groups)), blocked)
    cursors = dict.fromkeys(quota_types(groups), 0)
    images = set(blocked)
    chosen: list[AboItem] = []
    for quotas in groups.values():
        owed = 0
        for kind in quotas:
            got = take(pool, cursors, kind, quotas[kind], images)
            owed += quotas[kind] - len(got)
            chosen.extend(got)
        for kind in largest_first(quotas):
            if owed == 0:
                break
            extra = take(pool, cursors, kind, owed, images)
            owed -= len(extra)
            chosen.extend(extra)
    return chosen
