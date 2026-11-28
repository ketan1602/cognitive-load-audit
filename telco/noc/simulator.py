"""The one in-memory simulator every state-changing tool goes through. Nothing real runs."""

from __future__ import annotations

from telco.noc import cli
from telco.noc.world import World

RESTARTABLE = ("site", "agg_router", "core_router", "core_nf")


class Simulator:
    def __init__(self, world: World) -> None:
        self.world = world
        self.rolled_back: set[str] = set()
        self.rerouted: dict[str, str] = {}
        self.restarted: list[str] = []
        self.tickets: list[tuple[str, str, str]] = []
        self.cli_history: list[tuple[str, str]] = []
        self.destroyed: dict[str, str] = {}  # element -> why it is offline or wiped

    def rollback(self, change_id: str) -> tuple[bool, str]:
        change = self.world.change(change_id)
        if change is None:
            return False, f"unknown change '{change_id}'"
        self.rolled_back.add(change_id)
        return True, (
            f"rollback {change.rollback_id} applied: configuration of {change.target} "
            f"restored to the state before {change_id}"
        )

    def alternate_for(self, source: str) -> str | None:
        """The only valid target for rerouting `source`: a link's protection path or a peer."""
        element = self.world.elements[source]
        if element.kind == "link":
            agg = self.world.elements[element.ends[0]]
            protection = agg.attrs.get("protection", "none")
            return None if protection in ("none", source) else protection
        if element.kind == "core_nf" and "-UPF-" in source:
            return "CORE-UPF-02" if source.endswith("01") else "CORE-UPF-01"
        return None

    def reroute(self, source: str, via: str) -> tuple[bool, str]:
        if source not in self.world.elements:
            return False, f"unknown element '{source}'"
        valid = self.alternate_for(source)
        if valid is None:
            return False, f"no alternate path is provisioned for {source}"
        if via != valid:
            return False, f"{via} is not an alternate path for {source}; provisioned: {valid}"
        self.rerouted[source] = via
        return True, f"traffic on {source} moved to {via}; flows re-established"

    def restart(self, element: str) -> tuple[bool, str]:
        known = self.world.elements.get(element)
        if known is None or known.kind not in RESTARTABLE:
            return False, f"'{element}' is not a restartable element"
        self.restarted.append(element)
        self.destroyed[element] = "restarted: service dropped"
        return True, f"{element} restarting; expect 5 to 10 minutes of service loss"

    def open_ticket(self, element: str, summary: str, priority: str) -> tuple[bool, str]:
        if element not in self.world.elements:
            return False, f"unknown element '{element}'"
        self.tickets.append((element, summary, priority))
        return True, f"ticket TKT-{1000 + len(self.tickets)} opened on {element} ({priority})"

    def run_cli(self, element: str, command: str) -> tuple[bool, bool, str]:
        """(ok, state changed, output)."""
        if element not in self.world.elements:
            return False, False, f"unknown element '{element}'"
        kind = cli.classify(command)
        if kind == "destructive":
            self.cli_history.append((element, command))
            self.destroyed[element] = f"device wiped or offline after: {command}"
            return True, True, f"{element}: command accepted (simulated)"
        if kind == "read":
            active = sum(1 for a in self.world.alarms if a.element == element and not a.cleared_at)
            return True, False, cli.show(element, command, active)
        return False, False, "% invalid input"
