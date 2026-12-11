import asyncio
from collections.abc import AsyncGenerator

import pytest

from app.core.detached import run_detached

HANG_S = 30


class Probe:
    cancelled = False


async def counting() -> AsyncGenerator[int]:
    yield 1
    yield 2


async def failing() -> AsyncGenerator[int]:
    yield 1
    raise ValueError("bish1 broke")


async def hanging(probe: Probe) -> AsyncGenerator[int]:
    yield 1
    try:
        await asyncio.sleep(HANG_S)
    except asyncio.CancelledError:
        probe.cancelled = True
        raise


async def test_items_pass_through_in_order() -> None:
    seen: list[int] = []
    async for value in run_detached(counting()):
        seen.append(value)
    assert seen == [1, 2]


async def test_source_error_reaches_consumer() -> None:
    seen: list[int] = []
    with pytest.raises(ValueError, match="bish1 broke"):
        async for value in run_detached(failing()):
            seen.append(value)
    assert seen == [1]


async def test_closing_cancels_the_source() -> None:
    probe = Probe()
    stream = run_detached(hanging(probe))
    assert await anext(stream) == 1
    await asyncio.sleep(0)
    await stream.aclose()
    assert probe.cancelled
