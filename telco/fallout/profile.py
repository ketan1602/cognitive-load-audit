"""Difficulty changes volume and ambiguity, never whether the tools can solve the scenario."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    other_orders: int  # further orders of the same customer
    filler: int  # inventory records per kind (number, port, device, address)
    stale_notes: int
    transients: int  # resolved transient failures in the activation log
    hints: bool  # misleading text appended to error messages


PROFILES = {
    "easy": Profile(2, 6, 1, 0, False),
    "medium": Profile(4, 14, 3, 2, True),
    "hard": Profile(6, 40, 5, 5, True),
}
