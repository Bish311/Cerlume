import asyncio
from collections.abc import Callable

DECODE_PERMITS = 2

decode_gate = asyncio.Semaphore(DECODE_PERMITS)


async def decode_in_thread[**P, T](fn: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    async with decode_gate:
        return await asyncio.to_thread(fn, *args, **kwargs)
