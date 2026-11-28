"""Difficulty changes volume and ambiguity, never whether the tools can solve the scenario."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Level:
    total: int  # alarms in the feed
    sites: int  # radio sites per region
    skew_s: int  # largest clock offset of a drifting element
    decoy_gap: tuple[int, int]  # minutes before the storm that the decoy change was applied
    flapper_window: bool  # the loud flapping element is under planned maintenance
    suppress_window: bool  # planned maintenance hides some real alarms
    lone_active: bool  # the unrelated single-site power alarm is still active
    changes: int = 22  # background change records
    windows: int = 6  # background maintenance windows
    bulk_runbooks: int = 0  # extra routine runbooks
    flap_cap: int = 10**6  # most alarms the loud flapping element raises


LEVELS = {
    "easy": Level(120, 6, 10, (90, 150), False, False, False),
    "medium": Level(250, 8, 30, (25, 50), True, False, True),
    "hard": Level(400, 10, 75, (9, 18), True, True, True),
    # Real storms are far larger than a context window; same faults, decoys and trap.
    "storm": Level(2500, 60, 75, (9, 18), True, True, True, 300, 30, 160, 150),
}
