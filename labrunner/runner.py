"""Runs sequences on instruments, with timeouts, retries and progress callbacks."""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Callable

from .instruments import Oscilloscope, SignalGenerator
from .sequence import Sequence, Step

log = logging.getLogger("labrunner")


@dataclass
class Measurement:
    run: str
    step: int
    repeat: int
    freq_hz: float
    amp_v: float
    quantity: str
    value: float
    t: float


class Runner:
    def __init__(self, gen: SignalGenerator, scope: Oscilloscope, timeout_s: float = 2.0, retries: int = 2,
                 on_result: Callable[[Measurement], None] | None = None):
        self.gen, self.scope = gen, scope
        self.timeout_s, self.retries = timeout_s, retries
        self.on_result = on_result

    async def _with_retry(self, coro_fn, what: str):
        for attempt in range(self.retries + 1):
            try:
                return await asyncio.wait_for(coro_fn(), self.timeout_s)
            except (asyncio.TimeoutError, OSError) as e:
                log.warning("%s failed (attempt %d/%d): %s", what, attempt + 1, self.retries + 1, e)
                if attempt == self.retries:
                    raise

    async def _measure_all(self, seq: Sequence, i: int, r: int, step: Step) -> list[Measurement]:
        # measurements on one step run concurrently; the instrument lock keeps SCPI traffic ordered
        async def one(q: str) -> Measurement:
            v = await self._with_retry(lambda: self.scope.measure(q), f"measure {q}")
            return Measurement(seq.name, i, r, step.freq_hz, step.amp_v, q, v, time.time())
        return list(await asyncio.gather(*(one(q) for q in step.measure)))

    async def run(self, seq: Sequence) -> list[Measurement]:
        results: list[Measurement] = []
        await self.gen.reset()
        await self.gen.output(True)
        try:
            for i, step in enumerate(seq.steps):
                await self._with_retry(lambda: self.gen.configure(step.freq_hz, step.amp_v), f"configure step {i}")
                await asyncio.sleep(step.settle_s)
                for r in range(step.repeats):
                    for m in await self._measure_all(seq, i, r, step):
                        results.append(m)
                        if self.on_result:
                            self.on_result(m)
        finally:
            await self.gen.output(False)  # never leave the output on after an error
        log.info("run %s: %d measurements", seq.name, len(results))
        return results
