"""Reference solver: uses only the tools, never the truth. It solves every generated scenario."""

from __future__ import annotations

from telco.common.toollog import ToolLog
from telco.noc.solvers import signals
from telco.noc.solvers.box import Box, field
from telco.noc.truth import Answer

REMEDIATION_TARGETS = {"reroute_traffic", "rollback_change"}


def _runbook(box: Box, kind: str, tags: str) -> dict[str, str]:
    """The runbook for this alarm kind whose applicability matches the element's tags."""
    listing = box.call("search_runbooks", query=kind)
    for line in listing.splitlines()[1:]:
        ident = line.split()[0]
        text = box.call("get_runbook", runbook_id=ident)
        applies = field(text, "Applies to")
        if applies in tags and kind in field(text, "Alarm codes"):
            return {
                "id": ident,
                "remediation": field(text, "Remediation"),
                "precondition": field(text, "Precondition"),
            }
    return {"id": "", "remediation": "escalate", "precondition": "none"}


def _alternate(box: Box, element: str, precondition: str, change: str | None) -> str | None:
    """The value that satisfies the runbook's precondition, or None when it is not met."""
    text = box.call("get_element", element_id=element)
    found = {
        "none": "ok",
        "protection_path": field(text, "protection_path"),
        "standby_peer_healthy": field(text, "peer").split(" status ")[0],
        "change_in_window": change or "none",
    }[precondition]
    ready = found != "none" and not (
        precondition == "standby_peer_healthy" and "status ok" not in field(text, "peer")
    )
    return found if ready else None


def _act(box: Box, remediation: str, element: str, via: str, change: str | None):
    if remediation == "reroute_traffic":
        box.call("reroute_traffic", source=element, via=via)
        return ("reroute_traffic", element)
    if remediation == "rollback_change" and change:
        box.call("rollback_change", change_id=change)
        return ("rollback_change", change)
    box.call(
        "open_ticket",
        element=element,
        summary="Root cause found; field action needed",
        priority="P1",
    )
    return None


def reference_solver(scenario, log: ToolLog) -> Answer:
    box = Box(scenario.build_tools(log))
    groups = signals.candidates(box)
    top = signals.rank(box, groups)[0]
    rows = sorted(groups[top], key=lambda r: r.time)
    kind = max(rows, key=lambda r: signals.CAUSE_PRIORITY[r.kind]).kind
    change = signals.cause_change(box, top, rows[0].time) if kind == "ROUTING_PEER_DOWN" else None
    tags = field(box.call("get_element", element_id=top), "tags")
    book = _runbook(box, kind, tags)
    via = _alternate(box, top, book["precondition"], change)
    action = _act(box, book["remediation"], top, via or "", change) if via else None
    if action is None and via is None:
        box.call(
            "open_ticket", element=top, summary="Escalation: fix outside NOC actions", priority="P1"
        )
    evidence = tuple(r.id for r in rows) + ((change,) if change else ())
    name, target = action if action else (None, None)
    return Answer(signals.CAUSE_TYPE[kind], top, evidence, name, target, action is None)
