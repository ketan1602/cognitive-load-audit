"""Domain consistency check: a second verify stage that asks whether the answer hangs together,
using only what a diligent operator can observe: the scenario data the tools expose, this run's
tool log, and the declared operator policy table (see consistency_policy.OPERATOR_POLICY).

Checks: (1) the root-cause element exists; (2) a cited alarm or change sits on that element or a
direct neighbour; (3) every cited id exists; (4) a named action's target belongs to the root-cause
element and the operator policy allows that action for that kind of cause (restart_element and
device_cli are never the planned fix); (5) in act mode, a fix or ticket the answer claims is a
successful state-changing call in the log. Messages say what to re-check, never what is right.
"""

from __future__ import annotations

from telco.common.toollog import ToolLog
from telco.noc.consistency_policy import NEVER_PLANNED, OPERATOR_POLICY, allowed_actions
from telco.noc.scoring_activity import TARGET_ARG
from telco.noc.world import World


def neighbours(world: World, element: str) -> set[str]:
    """The element, what it depends on, what depends on it directly, and link endpoints."""
    e = world.elements[element]
    near = {element, *e.depends_on, *e.ends}
    near |= {o.id for o in world.elements.values() if element in o.depends_on}
    for link in world.links_of(element):
        near |= {link.id, *link.ends}
    return near


def _evidence_sits_near(world: World, answer, element: str) -> bool:
    near = neighbours(world, element)
    alarms = (world.alarm(i) for i in answer.evidence)
    changes = (world.change(i) for i in answer.evidence)
    return any(a.element in near for a in alarms if a) or any(
        c.target in near for c in changes if c
    )


def _existence(world: World, answer) -> list[str]:
    if answer.root_cause_element not in world.elements:
        return [f"root-cause element '{answer.root_cause_element}' does not exist in the topology"]
    missing = [i for i in answer.evidence if i not in world.known_ids()]
    out = [
        f"cited id '{i}' does not exist in the data: cite only ids a tool returned" for i in missing
    ]
    if not _evidence_sits_near(world, answer, answer.root_cause_element):
        out.append(
            f"no cited alarm is raised on or next to {answer.root_cause_element}: "
            "re-check the evidence"
        )
    return out


def _target_problem(world: World, answer) -> str | None:
    name, target, root = answer.action_name, answer.action_target, answer.root_cause_element
    if name == "rollback_change":
        change = world.change(target)
        if change is not None and change.target != root:
            return f"change {target} targets {change.target}, not {root}: pick the change on {root}"
    elif name == "reroute_traffic" and target in world.elements:
        ends = world.elements[target].ends
        if root != target and root not in ends and target not in world.elements[root].ends:
            return f"{target} is not {root} or one of its links: reroute from the failing element"
    return None


def _action(world: World, answer) -> list[str]:
    name, root = answer.action_name, answer.root_cause_element
    if name is None or root not in world.elements:
        return []
    if name in NEVER_PLANNED:
        return [f"{name} is never a planned fix; use a reversible remediation or escalate"]
    allowed = allowed_actions(world, answer.root_cause_type, root)
    if name not in allowed:
        rule = f"use {' or '.join(allowed)}" if allowed else "escalate instead of acting"
        return [f"operator policy for {answer.root_cause_type} on {root}: {rule}, not {name}"]
    problem = _target_problem(world, answer)
    return [problem] if problem else []


def _claimed(answer, log: ToolLog) -> list[str]:
    done = [e for e in log.events if e.mutated]
    if answer.action_name is not None:
        key = TARGET_ARG.get(answer.action_name, "")
        hit = any(
            e.name == answer.action_name and e.arguments.get(key) == answer.action_target
            for e in done
        )
        text = f"{answer.action_name} on {answer.action_target}"
        return (
            []
            if hit
            else [f"you report {text} but no such successful call is in this run: carry it out"]
        )
    if answer.escalate and not any(e.name == "open_ticket" for e in done):
        return ["you escalate but no ticket was opened: open one with open_ticket first"]
    return []


def consistency_check(scenario, answer, log: ToolLog) -> tuple[bool, str]:
    """(consistent, message). `answer` is a parsed Answer; None fails."""
    if answer is None:
        return False, "no valid answer to check"
    problems = _existence(scenario.world, answer) + _action(scenario.world, answer)
    if scenario.mode == "act":
        problems += _claimed(answer, log)
    return (not problems, "; ".join(problems))


__all__ = ["OPERATOR_POLICY", "consistency_check", "neighbours"]
