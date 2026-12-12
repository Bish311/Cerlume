from pathlib import Path

from app.core.deps import AppDeps
from app.core.errors import EvalFailure
from app.core.logging import get_logger
from eval.paraphrase import paraphrase
from eval.queries_io import save_queries
from eval.schemas import SLICE_PARAPHRASE, QueryRow

PARAPHRASE_ATTEMPTS = 2

logger = get_logger(__name__)


async def paraphrased_row(deps: AppDeps, row: QueryRow) -> QueryRow | None:
    for _ in range(PARAPHRASE_ATTEMPTS):
        try:
            text = await paraphrase(deps.llm, deps.settings, row.query)
        except EvalFailure as error:
            logger.warning("paraphrase of %s rejected: %s", row.id, error)
        else:
            return row.model_copy(update={"query": text})
    logger.warning("skipping %s, no usable paraphrase", row.id)
    return None


async def with_paraphrases(deps: AppDeps, rows: list[QueryRow], path: Path) -> list[QueryRow]:
    done: list[QueryRow] = []
    for row in rows:
        if row.slice != SLICE_PARAPHRASE:
            done.append(row)
            continue
        rewritten = await paraphrased_row(deps, row)
        if rewritten is not None:
            done.append(rewritten)
        save_queries(path, done)
    return done
