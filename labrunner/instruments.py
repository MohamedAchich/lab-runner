"""Instrument drivers built on a small SCPI transport layer.

A transport sends SCPI commands and returns replies. SimulatedTransport emulates a
signal generator and an oscilloscope in memory; VisaTransport talks to real hardware
through PyVISA.
"""
from __future__ import annotations

import asyncio
import math
import random
from typing import Protocol


class Transport(Protocol):
    async def write(self, cmd: str) -> None: ...
    async def query(self, cmd: str) -> str: ...
    async def close(self) -> None: ...


class InstrumentError(RuntimeError):
    pass


class SimulatedTransport:
    """In-memory instrument that understands a subset of SCPI.

    It keeps a shared 'bench' state so the oscilloscope measures what the
    signal generator outputs, with configurable noise and latency.
    """

    def __init__(self, idn: str, bench: dict | None = None, latency: float = 0.005, noise: float = 0.01):
        self.idn = idn
        self.bench = bench if bench is not None else {"freq": 1e6, "amp": 1.0, "output": False}
        self.latency = latency
        self.noise = noise
        self.closed = False

    async def write(self, cmd: str) -> None:
        await asyncio.sleep(self.latency)
        head, _, arg = cmd.strip().partition(" ")
        head = head.upper()
        if head == "FREQ":
            self.bench["freq"] = float(arg)
        elif head == "VOLT":
            self.bench["amp"] = float(arg)
        elif head == "OUTP":
            self.bench["output"] = arg.strip().upper() in ("ON", "1")
        elif head == "*RST":
            self.bench.update(freq=1e6, amp=1.0, output=False)
        else:
            raise InstrumentError(f"{self.idn}: unknown command {cmd!r}")

    async def query(self, cmd: str) -> str:
        await asyncio.sleep(self.latency)
        q = cmd.strip().upper()
        if q == "*IDN?":
            return self.idn
        if q == "FREQ?":
            return repr(self.bench["freq"])
        if q == "VOLT?":
            return repr(self.bench["amp"])
        if q == "MEAS:VPP?":
            vpp = 2 * self.bench["amp"] if self.bench["output"] else 0.0
            return repr(vpp * (1 + random.gauss(0, self.noise)))
        if q == "MEAS:FREQ?":
            f = self.bench["freq"] if self.bench["output"] else math.nan
            return repr(f * (1 + random.gauss(0, self.noise / 10)))
        raise InstrumentError(f"{self.idn}: unknown query {cmd!r}")

    async def close(self) -> None:
        self.closed = True


class VisaTransport:
    """PyVISA transport. Blocking VISA calls run in a worker thread so the event loop stays free."""

    def __init__(self, resource: str, backend: str = "@py", timeout_ms: int = 2000):
        import pyvisa  # optional dependency

        self._rm = pyvisa.ResourceManager(backend)
        self._inst = self._rm.open_resource(resource)
        self._inst.timeout = timeout_ms

    async def write(self, cmd: str) -> None:
        await asyncio.to_thread(self._inst.write, cmd)

    async def query(self, cmd: str) -> str:
        return (await asyncio.to_thread(self._inst.query, cmd)).strip()

    async def close(self) -> None:
        await asyncio.to_thread(self._inst.close)


class Instrument:
    def __init__(self, name: str, transport: Transport):
        self.name = name
        self.t = transport
        self._lock = asyncio.Lock()  # one command at a time per instrument

    async def identify(self) -> str:
        async with self._lock:
            return await self.t.query("*IDN?")

    async def reset(self) -> None:
        async with self._lock:
            await self.t.write("*RST")


class SignalGenerator(Instrument):
    async def configure(self, freq_hz: float, amp_v: float) -> None:
        if freq_hz <= 0 or amp_v < 0:
            raise ValueError("frequency must be > 0 and amplitude >= 0")
        async with self._lock:
            await self.t.write(f"FREQ {freq_hz}")
            await self.t.write(f"VOLT {amp_v}")

    async def output(self, on: bool) -> None:
        async with self._lock:
            await self.t.write(f"OUTP {'ON' if on else 'OFF'}")


class Oscilloscope(Instrument):
    async def measure(self, quantity: str) -> float:
        cmd = {"vpp": "MEAS:VPP?", "freq": "MEAS:FREQ?"}[quantity]
        async with self._lock:
            return float(await self.t.query(cmd))
