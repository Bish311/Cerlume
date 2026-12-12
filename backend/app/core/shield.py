import asyncio
from collections.abc import Awaitable


async def shielded[R](work: Awaitable[R]) -> R:
    task = asyncio.ensure_future(work)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.shield(task)
        raise
