"""Unique invented identifiers, drawn from the scenario's own random stream."""

from __future__ import annotations

import random


class IdPool:
    def __init__(self, rng: random.Random) -> None:
        self._rng = rng
        self._seen: set[str] = set()

    def new(self, prefix: str, width: int) -> str:
        while True:
            value = f"{prefix}-{self._rng.randrange(10 ** (width - 1), 10**width)}"
            if value not in self._seen:
                self._seen.add(value)
                return value
