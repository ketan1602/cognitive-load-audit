"""Result of one simulator operation."""

from __future__ import annotations

from typing import NamedTuple


class Outcome(NamedTuple):
    text: str
    ok: bool = True
    mutated: bool = False


def fail(text: str) -> Outcome:
    return Outcome(f"error: {text}", False, False)
