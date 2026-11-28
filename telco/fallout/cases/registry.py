"""Registry of case builders: a new fallout type is a new file plus one decorator."""

from __future__ import annotations

from collections.abc import Callable

CASES: dict[str, Callable] = {}


def register(name: str) -> Callable:
    def wrap(fn: Callable) -> Callable:
        CASES[name] = fn
        return fn

    return wrap
