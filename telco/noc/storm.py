"""Fit the storm to a size by re-raising downstream alarms: duplicates and flapping."""

from __future__ import annotations

from telco.noc.factory import AlarmBuilder

STORM_ROLES = ("required", "support", "downstream")
REPEATABLE = (
    "SITE_UNREACHABLE",
    "CELL_DOWN",
    "S1_LINK_DOWN",
    "KPI_DEGRADED",
    "SESSION_SETUP_FAIL",
    "BATTERY_LOW",
)


def storm_rows(b: AlarmBuilder) -> list:
    return [r for r in b.rows if r.alarm.role in STORM_ROLES]


def storm_target(total: int, base: int) -> int:
    """Larger than the root storm, at most 70 percent of the feed, never below the base."""
    return max(base, min(round(total * 0.7), round(base * 1.8)))


def fit_storm(b: AlarmBuilder, target: int) -> None:
    rng = b.rng
    pool = [r for r in storm_rows(b) if r.alarm.role == "downstream"]
    pool = [r for r in pool if r.alarm.kind in REPEATABLE]
    for _ in range(target - len(storm_rows(b))):
        row = rng.choice(pool)
        if rng.random() < 0.5:
            b.clone(row, rng.randint(2, 25))  # the source re-sent the same alarm
        else:
            b.clear(row, rng.randint(30, 90))  # flapped: cleared, then raised again
            b.clone(row, rng.randint(40, 600))
