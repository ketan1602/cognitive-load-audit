"""Timestamps are ISO-8601 UTC strings: they sort as text, so records keep them as strings."""

from __future__ import annotations

from datetime import datetime, timedelta

ISO = "%Y-%m-%dT%H:%M:%SZ"
_FORMATS = ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M")


def fmt(t: datetime) -> str:
    return t.strftime(ISO)


def secs(n: float) -> timedelta:
    return timedelta(seconds=n)


def mins(n: float) -> timedelta:
    return timedelta(minutes=n)


def parse_loose(text: str, day: str) -> str | None:
    """ISO text from 'YYYY-MM-DDTHH:MM[:SS][Z]' or 'HH:MM[:SS]' on `day`; None if invalid."""
    raw = text.strip().rstrip("Z")
    if "T" not in raw and ":" in raw:
        raw = f"{day}T{raw}"
    for pattern in _FORMATS:
        try:
            return fmt(datetime.strptime(raw, pattern))
        except ValueError:
            continue
    return None
