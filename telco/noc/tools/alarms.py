"""Alarm lookups. Paged at 20 rows; filters narrow the feed, nothing returns it whole."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from harness_core.kernel.contracts import RiskTier

from telco.noc.kinds import SEVERITIES
from telco.noc.render import alarm_line
from telco.noc.timeutil import parse_loose
from telco.noc.tools.base import NocTool, Reply, error, page_of, schema, string


def _matches(a, f: Mapping[str, Any]) -> bool:
    state = f.get("state", "any")
    checks = (
        f.get("element") in (None, a.element),
        f.get("severity") in (None, a.severity),
        f.get("kind") in (None, a.kind),
        state == "any" or (state == "active") == (not a.cleared_at),
        f.get("since") is None or a.raised_at >= f["since"],
        f.get("until") is None or a.raised_at <= f["until"],
        f.get("text") is None or f["text"].lower() in (a.text + " " + a.note).lower(),
    )
    return all(checks)


class QueryAlarms(NocTool):
    name = "query_alarms"
    family = "alarms"
    description = (
        "Search the alarm feed, oldest first, 20 per page. Filter by element id, severity, kind "
        "(for example LOS or SITE_UNREACHABLE), state, a time window and free text."
    )
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(
        [],
        element=string("Element id, for example AGG-BRK-01."),
        severity={"type": "string", "enum": list(SEVERITIES)},
        kind=string("Alarm kind code."),
        state={"type": "string", "enum": ["active", "cleared", "any"]},
        since=string("Start of window: ISO time or HH:MM on the incident day."),
        until=string("End of window: ISO time or HH:MM on the incident day."),
        text=string("Case-insensitive text to find in the alarm text or note."),
        page={"type": "integer", "minimum": 1},
    )

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        filters = dict(arguments)
        for key in ("since", "until"):
            if key in filters:
                filters[key] = parse_loose(filters[key], self.world.day)
                if filters[key] is None:
                    return error(f"'{key}' is not a valid time")
        rows = [a for a in self.world.alarms if _matches(a, filters)]
        chosen, header = page_of(rows, arguments.get("page", 1))
        lines = [header] + [alarm_line_short(a) for a in chosen]
        return Reply("\n".join(lines), seen=tuple(a.id for a in chosen))


def alarm_line_short(a) -> str:
    """Listing row: a note is flagged, its content is only shown by get_alarm."""
    state = "active" if not a.cleared_at else f"cleared {a.cleared_at[11:19]}"
    flags = (f" [maint {a.maint}]" if a.maint else "") + (" [note]" if a.note else "")
    return f"{a.id} {a.raised_at} {a.severity} {a.kind} {a.element} {state}{flags} | {a.text}"


class GetAlarm(NocTool):
    name = "get_alarm"
    family = "alarms"
    description = "Full detail of one alarm, including any operator note."
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(["alarm_id"], alarm_id=string("Alarm id, ALM-000123."))

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        alarm = self.world.alarm(arguments["alarm_id"])
        if alarm is None:
            return error(f"unknown alarm '{arguments['alarm_id']}'")
        return Reply(alarm_line(alarm), seen=(alarm.id,))
