import asyncio
import threading

from app.core.decode import DECODE_PERMITS, decode_in_thread

CALLS = 5
HOLD_TIMEOUT_S = 5.0


class Probe:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.release = threading.Event()
        self.running = 0
        self.peak = 0

    def work(self, value: int) -> int:
        with self.lock:
            self.running += 1
            self.peak = max(self.peak, self.running)
        self.release.wait(HOLD_TIMEOUT_S)
        with self.lock:
            self.running -= 1
        return value * 2


async def test_decodes_run_at_most_permit_count_at_once() -> None:
    probe = Probe()
    tasks: list[asyncio.Task[int]] = []
    expected: list[int] = []
    for n in range(CALLS):
        tasks.append(asyncio.create_task(decode_in_thread(probe.work, n)))
        expected.append(n * 2)
    while probe.peak < DECODE_PERMITS:
        await asyncio.sleep(0)
    await asyncio.sleep(0.05)
    probe.release.set()
    results = await asyncio.gather(*tasks)
    assert probe.peak == DECODE_PERMITS
    assert results == expected
