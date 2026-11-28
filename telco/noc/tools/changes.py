"""Change log and maintenance calendar lookups."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from harness_core.kernel.contracts import RiskTier

from telco.noc.render import change_line
from telco.noc.timeutil import parse_loose
from telco.noc.tools.base import NocTool, Reply, error, page_of, schema, string

WINDOW = {"since": string("ISO time or HH:MM"), "until": string("ISO time or HH:MM")}


def _bounds(world, arguments: Mapping[str, Any]) -> tuple[str, str] | None:
    since = parse_loose(arguments.get("since", "0001-01-01T00:00"), world.day)
    until = parse_loose(arguments.get("until", "9999-12-31T23:59"), world.day)
    return None if since is None or until is None else (since, until)


class ListChanges(NocTool):
    name = "list_changes"
    family = "changes"
    description = "Change log entries, newest first, 20 per page. Filter by target element or time."
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(
        [], element=string("Target element id."), page={"type": "integer", "minimum": 1}, **WINDOW
    )

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        bounds = _bounds(self.world, arguments)
        if bounds is None:
            return error("'since' or 'until' is not a valid time")
        rows = [
            c
            for c in reversed(self.world.changes)
            if arguments.get("element") in (None, c.target) and bounds[0] <= c.start <= bounds[1]
        ]
        chosen, header = page_of(rows, arguments.get("page", 1))
        lines = [header] + [
            f"{c.id} {c.start} target={c.target} {c.status} | {c.summary}" for c in chosen
        ]
        return Reply("\n".join(lines))


class GetChange(NocTool):
    name = "get_change"
    family = "changes"
    description = "Full detail of one change: window, owner, rollback id and reviewer comments."
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(["change_id"], change_id=string("Change id, CHG-12345."))

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        change = self.world.change(arguments["change_id"])
        if change is None:
            return error(f"unknown change '{arguments['change_id']}'")
        status = (
            "rolled_back (this session)" if change.id in self.sim.rolled_back else change.status
        )
        return Reply(change_line(change).replace(f"status={change.status}", f"status={status}"))


class MaintenanceWindows(NocTool):
    name = "maintenance_windows"
    family = "changes"
    description = "Planned maintenance windows, filtered by element in scope or time overlap."
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema([], element=string("Element id in scope."), **WINDOW)

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        bounds = _bounds(self.world, arguments)
        if bounds is None:
            return error("'since' or 'until' is not a valid time")
        rows = [
            w
            for w in self.world.windows
            if arguments.get("element") in (None, *w.scope)
            and w.end >= bounds[0]
            and w.start <= bounds[1]
        ]
        lines = [f"{len(rows)} windows"] + [
            f"{w.id} {w.start} to {w.end} scope={','.join(w.scope)} | {w.description}" for w in rows
        ]
        return Reply("\n".join(lines))
