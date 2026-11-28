"""Fixed synthetic clock: every timestamp is an offset from one base instant."""

from __future__ import annotations

from datetime import datetime, timedelta

BASE = datetime(2026, 11, 25, 6, 0, 0)


def stamp(minutes: float) -> str:
    return (BASE + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")


def day(days: int) -> str:
    return (BASE + timedelta(days=days)).strftime("%Y-%m-%d")
