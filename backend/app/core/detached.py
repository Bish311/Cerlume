import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing
from dataclasses import dataclass

import anyio

QUEUE_SIZE = 1


@dataclass(frozen=True)
class Item[T]:
    value: T


@dataclass(frozen=True)
class Failed:
    error: Exception


@dataclass(frozen=True)
class Ended:
    pass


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
    await queue.put(Ended())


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
        with anyio.CancelScope(shield=True):
            await asyncio.wait([worker])
