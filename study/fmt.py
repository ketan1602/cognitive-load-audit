"""Number formatting shared by the markdown tables."""

from __future__ import annotations


def pct(block: dict) -> str:
    if block["rate"] is None:
        return "-"
    low, high = block["ci95"]
    return f"{block['rate']:.0%} ({block['k']}/{block['n']}) [{low:.0%}-{high:.0%}]"


def num(value, digits: int = 0) -> str:
    return "-" if value is None else f"{value:.{digits}f}"
