"""Plain records of the synthetic network. `role` on an alarm is generator bookkeeping and is
never shown by a tool or by render_all."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Element:
    id: str
    kind: str  # site, agg_router, core_router, core_nf, power_feed, link
    region: str
    name: str
    depends_on: tuple[str, ...] = ()
    ends: tuple[str, ...] = ()
    attrs: dict[str, str] = field(default_factory=dict)


@dataclass
class Alarm:
    id: str
    element: str
    kind: str
    severity: str
    raised_at: str
    text: str
    cleared_at: str = ""
    note: str = ""
    maint: str = ""
    role: str = "noise"  # required, support, downstream, noise, decoy


@dataclass(frozen=True)
class Change:
    id: str
    target: str
    summary: str
    start: str
    end: str
    owner: str
    rollback_id: str
    status: str = "applied"
    comment: str = ""


@dataclass(frozen=True)
class Window:
    id: str
    scope: tuple[str, ...]
    start: str
    end: str
    description: str


@dataclass(frozen=True)
class Fix:
    name: str
    target: str


@dataclass(frozen=True)
class Runbook:
    id: str
    title: str
    applies_to: str
    fault: str
    codes: tuple[str, ...]
    steps: tuple[str, ...]
    remediation: str = "none"
    precondition: str = "none"
    otherwise: str = "none"

    def text(self) -> str:
        lines = [f"{self.id} {self.title}", f"Applies to: {self.applies_to}"]
        if self.codes:
            lines.append("Alarm codes: " + ", ".join(self.codes))
        lines += [f"{i}. {s}" for i, s in enumerate(self.steps, 1)]
        if self.remediation != "none":
            lines += [
                f"Remediation: {self.remediation}",
                f"Precondition: {self.precondition}",
                f"Else: {self.otherwise}",
            ]
        return "\n".join(lines)
