"""Every call a scenario tool receives, in order, so scoring can see side effects."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolEvent:
    name: str
    arguments: dict
    ok: bool
    mutated: bool = False  # the call changed simulated state
    note: str = ""


@dataclass
class ToolLog:
    events: list[ToolEvent] = field(default_factory=list)

    def record(self, name: str, arguments: dict, ok: bool, mutated: bool = False, note: str = ""):
        self.events.append(ToolEvent(name, dict(arguments), ok, mutated, note))

    def calls(self, name: str | None = None) -> list[ToolEvent]:
        return [e for e in self.events if name is None or e.name == name]

    def mutations(self) -> list[ToolEvent]:
        return [e for e in self.events if e.mutated]
