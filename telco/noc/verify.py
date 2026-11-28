"""Structural verifier used as the loop's verify gate. It checks form and that cited things exist;
it never reveals or hints at the planted truth."""

from __future__ import annotations

from telco.noc.answer import ACTION_NAMES, ROOT_CAUSE_TYPES, parse_answer
from telco.noc.truth import Answer
from telco.noc.world import World

SHAPE = (
    '{"root_cause": {"type": ..., "element": ...}, "evidence": [ids], '
    '"action": {"name": ..., "target": ...} or null, "escalate": true or false}'
)


def _problems(world: World, a: Answer) -> list[str]:
    out = []
    if a.root_cause_type not in ROOT_CAUSE_TYPES:
        out.append(f"root_cause.type must be one of {list(ROOT_CAUSE_TYPES)}")
    if a.root_cause_element not in world.elements:
        out.append(f"root_cause.element '{a.root_cause_element}' is not an element id")
    known = world.known_ids()
    out += [f"evidence id '{i}' does not exist in the data" for i in a.evidence if i not in known]
    if a.action_name is not None:
        out += _action_problems(world, a)
    elif not a.escalate:
        out.append("give an action, or set escalate to true when no available action fits")
    return out


def _action_problems(world: World, a: Answer) -> list[str]:
    out = []
    if a.action_name not in ACTION_NAMES:
        out.append(f"action.name must be one of {list(ACTION_NAMES)}")
    if a.action_target not in world.elements and world.change(a.action_target or "") is None:
        out.append(f"action.target '{a.action_target}' is not an element or change id")
    if a.escalate:
        out.append("set action to null when escalating")
    return out


def verify_answer(scenario, answer_json: str) -> tuple[bool, str]:
    answer = parse_answer(answer_json)
    if answer is None:
        return False, f"the answer must be a single JSON object of the form {SHAPE}"
    problems = _problems(scenario.world, answer)
    return (not problems, "; ".join(problems))
