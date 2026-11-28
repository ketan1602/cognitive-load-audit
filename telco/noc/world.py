"""Everything the tools and the renderer can see."""

from __future__ import annotations

from dataclasses import dataclass

from telco.noc import graph
from telco.noc.records import Alarm, Change, Element, Runbook, Window

ACTIVE_SEVERE = ("critical", "major")


@dataclass
class World:
    elements: dict[str, Element]
    alarms: list[Alarm]
    changes: list[Change]
    windows: list[Window]
    runbooks: list[Runbook]
    t0: str  # start of the storm, ISO text

    @property
    def day(self) -> str:
        return self.t0[:10]

    def alarm(self, ident: str) -> Alarm | None:
        return next((a for a in self.alarms if a.id == ident), None)

    def change(self, ident: str) -> Change | None:
        return next((c for c in self.changes if c.id == ident), None)

    def runbook(self, ident: str) -> Runbook | None:
        return next((r for r in self.runbooks if r.id == ident), None)

    def links_of(self, element_id: str) -> list[Element]:
        return [e for e in self.elements.values() if e.kind == "link" and element_id in e.ends]

    def dependent_sites(self, element_id: str) -> list[str]:
        return graph.dependent_sites(self.elements, element_id)

    def path(self, src: str, dst: str) -> list[str] | None:
        return graph.path(self.elements, src, dst)

    def status(self, element_id: str) -> str:
        active = [a for a in self.alarms if a.element == element_id and not a.cleared_at]
        severe = [a for a in active if a.severity in ACTIVE_SEVERE]
        if not severe:
            return f"ok ({len(active)} minor alarms active)" if active else "ok"
        worst = "critical" if any(a.severity == "critical" for a in severe) else "major"
        return f"alarming (worst {worst}, {len(severe)} active)"

    def window_at(self, element_id: str, when: str) -> Window | None:
        return next(
            (w for w in self.windows if element_id in w.scope and w.start <= when <= w.end), None
        )

    def known_ids(self) -> set[str]:
        ids = {a.id for a in self.alarms} | {c.id for c in self.changes}
        return ids | {w.id for w in self.windows} | {r.id for r in self.runbooks}
