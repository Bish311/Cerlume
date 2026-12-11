from collections.abc import Awaitable, Callable

from pydantic import BaseModel

from app.core.errors import CerlumeError

MAX_RETRIES = 2
BACKOFF_BASE_S = 0.5

Send = Callable[[], Awaitable[BaseModel]]
Sleep = Callable[[float], Awaitable[None]]


def retrying[E: Exception](
    send: Send,
    sleep: Sleep,
    caught: type[E],
    classify: Callable[[E], tuple[CerlumeError, bool]],
) -> Send:
    async def attempt_with_retries() -> BaseModel:
        attempt = 0
        while True:
            try:
                return await send()
            except caught as error:
                failure, retryable = classify(error)
                if not retryable or attempt >= MAX_RETRIES:
                    raise failure from error
            await sleep(BACKOFF_BASE_S * 2**attempt)
            attempt += 1

    return attempt_with_retries
