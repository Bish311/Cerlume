import asyncio
import logging
from collections.abc import AsyncGenerator

import pytest

from app.core import detached
from app.core.detached import run_detached

SHORT_TIMEOUT_S = 0.05
STUBBORN_S = 0.4


class Probe:
    def __init__(self) -> None:
        self.cancelled = False
        self.release = asyncio.Event()


async def counting() -> AsyncGenerator[int]:
    yield 1
    yield 2


async def failing() -> AsyncGenerator[int]:
    yield 1
    raise ValueError("bish1 broke")


async def hanging(probe: Probe) -> AsyncGenerator[int]:
    yield 1
    try:
        await asyncio.Event().wait()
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


class Fatal(BaseException):
    pass


async def dying() -> AsyncGenerator[int]:
    yield 1
    raise Fatal("bish1 fatal")


async def stubborn(probe: Probe) -> AsyncGenerator[int]:
    yield 1
    try:
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        probe.cancelled = True
        await probe.release.wait()


async def test_non_exception_death_reaches_consumer() -> None:
    with pytest.raises(Fatal):
        async for _ in run_detached(dying()):
            pass


async def test_close_gives_up_on_a_source_that_ignores_cancel(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(detached, "DETACHED_CANCEL_TIMEOUT_S", SHORT_TIMEOUT_S)
    probe = Probe()
    logger = logging.getLogger("app.core.detached")
    logger.addHandler(caplog.handler)
    try:
        stream = run_detached(stubborn(probe))
        assert await anext(stream) == 1
        await asyncio.sleep(0)
        started = asyncio.get_running_loop().time()
        await stream.aclose()
        waited = asyncio.get_running_loop().time() - started
        probe.release.set()
        await asyncio.sleep(0)
        await asyncio.sleep(0)
    finally:
        logger.removeHandler(caplog.handler)
    assert probe.cancelled
    assert waited < STUBBORN_S
    assert "did not stop" in caplog.text


async def test_second_cancel_still_warns(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(detached, "DETACHED_CANCEL_TIMEOUT_S", SHORT_TIMEOUT_S)
    probe = Probe()
    logger = logging.getLogger("app.core.detached")
    logger.addHandler(caplog.handler)
    try:
        stream = run_detached(stubborn(probe))
        assert await anext(stream) == 1
        await asyncio.sleep(0)
        closer = asyncio.ensure_future(stream.aclose())
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        closer.cancel()
        with pytest.raises(asyncio.CancelledError):
            await closer
        await asyncio.sleep(STUBBORN_S)
        probe.release.set()
        await asyncio.sleep(0)
    finally:
        logger.removeHandler(caplog.handler)
    assert "did not stop" in caplog.text
