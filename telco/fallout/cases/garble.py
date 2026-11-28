"""Small, believable corruptions of an address or a serial."""

from __future__ import annotations

import random
import re


def _abbreviate(text: str) -> str:
    for long, short in (("Road", "Rd"), ("Street", "St"), ("Avenue", "Ave")):
        text = text.replace(long, short)
    return text


def _transpose(text: str) -> str:
    return re.sub(r"(\d)(\d)( [A-Z])", r"\2\1\3", text, count=1)


def _other_unit(text: str) -> str:
    return re.sub(
        r"Flat (\d)([A-D])",
        lambda m: f"Flat {m[1]}{'ABCD'[('ABCD'.index(m[2]) + 1) % 4]}",
        text,
        count=1,
    )


_ADDRESS = (_abbreviate, _transpose, _other_unit)


def garble_address(rng: random.Random, text: str) -> str:
    return rng.choice(_ADDRESS)(text)


def garble_serial(rng: random.Random, sn: str) -> str:
    """Swap two adjacent different digits after the prefix."""
    spots = [i for i in range(2, len(sn) - 1) if sn[i] != sn[i + 1]]
    i = rng.choice(spots)
    return sn[:i] + sn[i + 1] + sn[i] + sn[i + 2 :]
