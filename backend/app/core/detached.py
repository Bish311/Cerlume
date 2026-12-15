import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing
from dataclasses import dataclass

from app.core.logging import get_logger
from app.core.shield import shielded

QUEUE_SIZE = 1
DETACHED_CANCEL_TIMEOUT_S = 5.0
STUCK_MESSAGE = "detached stream did not stop within %s seconds of cancellation"

logger = get_logger(__name__)


@dataclass(frozen=True)
class Item[T]:
    value: T


@dataclass(frozen=True)
class Failed:
    error: BaseException


@dataclass(frozen=True)
class Ended:
    pass


def publish_death[T](queue: asyncio.Queue[Item[T] | Failed | Ended], error: BaseException) -> None:
    while queue.full():
        queue.get_nowait()
    queue.put_nowait(Failed(error))


async def pump[T](
    source: AsyncGenerator[T], queue: asyncio.Queue[Item[T] | Failed | Ended]
) -> None:
    try:
        async with aclosing(source) as items:
            async for value in items:
                await queue.put(Item(value))
    except Exception as error:
        await queue.put(Failed(error))
        return
    except BaseException as error:
        publish_death(queue, error)
        raise
    await queue.put(Ended())


async def reap(worker: asyncio.Task[None]) -> None:
    _, pending = await asyncio.wait([worker], timeout=DETACHED_CANCEL_TIMEOUT_S)
    if pending:
        logger.warning(STUCK_MESSAGE, DETACHED_CANCEL_TIMEOUT_S)
    elif not worker.cancelled():
        worker.exception()


async def run_detached[T](source: AsyncGenerator[T]) -> AsyncGenerator[T]:
    queue: asyncio.Queue[Item[T] | Failed | Ended] = asyncio.Queue(QUEUE_SIZE)
    worker = asyncio.create_task(pump(source, queue))
    try:
        while True:
            message = await queue.get()
            if isinstance(message, Ended):
                return
            if isinstance(message, Failed):
                raise message.error
            yield message.value
    finally:
        worker.cancel()
        await shielded(reap(worker))
