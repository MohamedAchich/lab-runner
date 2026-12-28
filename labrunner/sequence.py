"""Measurement sequences: a sweep of configurations, each followed by measurements."""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product


@dataclass(frozen=True)
class Step:
    freq_hz: float
    amp_v: float
    settle_s: float = 0.01
    measure: tuple[str, ...] = ("vpp", "freq")
    repeats: int = 1


@dataclass
class Sequence:
    name: str
    steps: list[Step] = field(default_factory=list)

    @classmethod
    def sweep(cls, name: str, freqs: list[float], amps: list[float], **kw) -> "Sequence":
        return cls(name, [Step(f, a, **kw) for f, a in product(freqs, amps)])

    @classmethod
    def from_dict(cls, d: dict) -> "Sequence":
        if "sweep" in d:
            s = d["sweep"]
            return cls.sweep(d["name"], s["freqs"], s["amps"], **{k: v for k, v in s.items() if k not in ("freqs", "amps")})
        return cls(d["name"], [Step(**{**st, "measure": tuple(st.get("measure", ("vpp", "freq")))}) for st in d["steps"]])
