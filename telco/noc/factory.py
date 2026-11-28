"""AlarmBuilder: collects alarms with their true time, then orders them by receipt and numbers them.
Each element may report with a clock offset, so `raised_at` is not exactly the true time."""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import datetime

from telco.noc.kinds import SEVERITY
from telco.noc.records import Alarm
from telco.noc.timeutil import fmt, secs


@dataclass
class Row:
    t: datetime
    alarm: Alarm


class AlarmBuilder:
    def __init__(self, rng: random.Random, skews: dict[str, int]) -> None:
        self.rng, self.skews, self.rows = rng, skews, []

    def add(
        self,
        t: datetime,
        element: str,
        kind: str,
        text: str,
        severity: str | None = None,
        role: str = "downstream",
        clear_after: float | None = None,
    ) -> Alarm:
        shown = t + secs(self.skews.get(element, 0))
        cleared = fmt(shown + secs(clear_after)) if clear_after else ""
        alarm = Alarm("", element, kind, severity or SEVERITY[kind], fmt(shown), text, cleared)
        alarm.role = role
        self.rows.append(Row(t, alarm))
        return alarm

    def clone(self, row: Row, delta_s: float, clear_after: float | None = None) -> Alarm:
        a = row.alarm
        return self.add(
            row.t + secs(delta_s), a.element, a.kind, a.text, a.severity, a.role, clear_after
        )

    def clear(self, row: Row, after_s: float) -> None:
        if not row.alarm.cleared_at:
            shown = datetime.strptime(row.alarm.raised_at, "%Y-%m-%dT%H:%M:%SZ")
            row.alarm.cleared_at = fmt(shown + secs(after_s))

    def finalize(self) -> list[Alarm]:
        ordered = sorted(enumerate(self.rows), key=lambda p: (p[1].t, p[0]))
        return [replace(r.alarm, id=f"ALM-{n:06d}") for n, (_, r) in enumerate(ordered, 1)]
