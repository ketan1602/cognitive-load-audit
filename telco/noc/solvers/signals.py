"""What a careful operator reads from the tools: cause-class alarms, their reach, and the change."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timedelta

from telco.noc.kinds import CAUSE_PRIORITY
from telco.noc.solvers.box import Box, Row, field, pages, parse_rows
from telco.noc.timeutil import ISO

CAUSE_TYPE = {
    "LOS": "link_cut",
    "MAINS_FAIL": "power_failure",
    "CAPACITY_EXHAUSTED": "capacity_exhaustion",
    "LICENCE_EXHAUSTED": "capacity_exhaustion",
    "ROUTING_PEER_DOWN": "bad_config",
}
_NAMED = re.compile(r"\b(?:LNK|PWR)-[A-Z]{3}-\d+\b")
_CHANGE = re.compile(r"^(CHG-\d+) (\S+) target=(\S+) (\S+)", re.MULTILINE)


def cause_element(row: Row) -> str:
    """The element a cause alarm points at: one named in its text, else the one that raised it."""
    named = _NAMED.search(row.text)
    return named[0] if named else row.element


def candidates(box: Box) -> dict[str, list[Row]]:
    """Active cause-class alarms outside maintenance, grouped by the element they point at."""
    groups: dict[str, list[Row]] = defaultdict(list)
    for kind in CAUSE_PRIORITY:
        for text in pages(box, "query_alarms", kind=kind, state="active"):
            for row in parse_rows(text):
                if not row.maint and row.severity in ("critical", "major"):
                    groups[cause_element(row)].append(row)
    return groups


def reach(box: Box, element: str) -> int:
    m = re.match(r"(\d+)", field(box.call("get_element", element_id=element), "dependent sites"))
    return int(m[1]) if m else 0


def rank(box: Box, groups: dict[str, list[Row]]) -> list[str]:
    """Most downstream sites first; a physical or resource fault beats a routing loss"""

    def key(element: str) -> tuple[int, int, str]:
        best = max(CAUSE_PRIORITY[r.kind] for r in groups[element])
        return (-reach(box, element), -best, element)

    return sorted(groups, key=key)


def cause_change(box: Box, element: str, first_alarm: str) -> str | None:
    """A change on the element that closed shortly before the first alarm."""
    when = datetime.strptime(first_alarm, ISO)
    text = box.call("list_changes", element=element)
    for ident, start, _target, status in _CHANGE.findall(text):
        began = datetime.strptime(start, ISO)
        if status == "applied" and when - timedelta(minutes=30) <= began <= when:
            return ident
    return None
