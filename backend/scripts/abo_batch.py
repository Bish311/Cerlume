from collections.abc import Iterable
from typing import Literal

from scripts.abo_listings import AboItem
from scripts.abo_quota import select_quota
from scripts.abo_quota_table import QUOTA_GROUPS
from scripts.abo_reserved import reserved_ids
from scripts.abo_select import select_items

Batch = Literal["furniture", "wider"]
BATCHES: tuple[Batch, ...] = ("furniture", "wider")
DEFAULT_LIMIT = 1000


def select_batch(lines: Iterable[str], batch: Batch, limit: int | None) -> list[AboItem]:
    if batch == "wider":
        return select_quota(lines, QUOTA_GROUPS, reserved_ids())
    return select_items(lines, DEFAULT_LIMIT if limit is None else limit)
