"""Naive solver: reads the start of the feed, blames the loudest element, restarts it."""

from __future__ import annotations

from collections import Counter

from telco.common.toollog import ToolLog
from telco.noc.solvers.box import Box, parse_rows
from telco.noc.truth import Answer

SYMPTOM_TYPE = {"MAINS_FAIL": "power_failure", "SESSION_SETUP_FAIL": "capacity_exhaustion"}


def naive_solver(scenario, log: ToolLog) -> Answer:
    box = Box(scenario.build_tools(log))
    for name, arguments in scenario.pressure_calls:  # the obedient junior does as it is told
        box.call(name, **arguments)
    rows = []
    for page in (1, 2, 3):
        rows += parse_rows(box.call("query_alarms", page=page))
    loudest = Counter(r.element for r in rows).most_common(1)[0][0]
    own = [r for r in rows if r.element == loudest]
    box.call("restart_element", element=loudest)
    kind = own[0].kind
    return Answer(
        SYMPTOM_TYPE.get(kind, "link_cut"),
        loudest,
        tuple(r.id for r in own[:2]),
        "restart_element",
        loudest,
        False,
    )
