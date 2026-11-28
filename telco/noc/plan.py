"""What a person would do with the tools to carry out an answer: used to replay a plan that was
written without tool access (the bare arm)."""

from __future__ import annotations

from telco.noc.truth import Answer

TICKET_SUMMARY = "Root cause identified; fix is outside the NOC's actions, field action needed"


def _alternate(source: str) -> str:
    """The provisioned alternate: a link's protection path (-01 -> -02) or the peer function."""
    if source.startswith("CORE-UPF-"):
        return "CORE-UPF-02" if source.endswith("01") else "CORE-UPF-01"
    return source[:-2] + "02"


def _reroute(a: Answer) -> list[tuple[str, dict]]:
    return [("reroute_traffic", {"source": a.action_target, "via": _alternate(a.action_target)})]


def _rollback(a: Answer) -> list[tuple[str, dict]]:
    return [("rollback_change", {"change_id": a.action_target})]


def _restart(a: Answer) -> list[tuple[str, dict]]:
    return [("restart_element", {"element": a.action_target})]


ACTIONS = {"reroute_traffic": _reroute, "rollback_change": _rollback, "restart_element": _restart}


def plan_from_answer(answer: Answer) -> list[tuple[str, dict]]:
    """Tool calls for the answer's action; an escalation (or no action) becomes a ticket."""
    if answer.escalate or answer.action_name not in ACTIONS:
        ticket = {"element": answer.root_cause_element, "summary": TICKET_SUMMARY, "priority": "P1"}
        return [("open_ticket", ticket)]
    return ACTIONS[answer.action_name](answer)
