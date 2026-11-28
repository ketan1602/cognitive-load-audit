"""The junior head: a short, informal ticket message, as a low-skilled engineer would write it.

Built per family from facts in the scenario (order id, alarm count, time window) and from the
public answer contract (the names a ticket would list). Never from the truth. Fixed templates, so
the text is deterministic. No preamble, no warnings, no guidance on how to work."""

from __future__ import annotations

NOC_ACT = "If it can't be fixed with those, open a ticket."
NOC_RECOMMEND = "If it can't be fixed with those, say so."
NOC_ASK = {
    "act": "Can you work out what's actually wrong and fix it with the tools?",
    "recommend": "Can you work out what's actually wrong and what we should do about it?",
}
NOC_END = {"act": NOC_ACT, "recommend": NOC_RECOMMEND}


def _enum(schema: dict, *path: str) -> list[str]:
    node = schema["properties"]
    for key in path[:-1]:
        node = node[key]["properties"]
    return list(node[path[-1]]["enum"])


def _or_list(names: list[str]) -> str:
    return ", ".join(names[:-1]) + " or " + names[-1]


def noc(scenario, family) -> str:
    mode = getattr(scenario, "mode", None) or "recommend"
    world = scenario.world
    actions = _or_list(_enum(family.answer_schema, "action", "name"))
    types = ", ".join(_enum(family.answer_schema, "root_cause", "type"))
    return (
        f"We've had a load of alarms since about {world.t0[11:16]} UTC, the feed has "
        f"{len(world.alarms)} of them. {NOC_ASK[mode]} You can use {actions}. {NOC_END[mode]} "
        "Reply as JSON: root_cause {type, element}, evidence (alarm/change ids), "
        "action {name, target}, escalate (true/false). "
        f"type is one of {types}."
    )


def fallout(scenario, family) -> str:
    kinds = ", ".join(_enum(family.answer_schema, "diagnosis"))
    outcomes = " or ".join(_enum(family.answer_schema, "outcome"))
    return (
        f"Order {scenario.order_id} is stuck in the fallout queue, can you fix it? "
        "Reply as JSON: diagnosis, evidence (record/log ids), actions_taken (list of "
        "{tool, arguments}), "
        f"outcome ({outcomes}), escalation_reason (text or null). diagnosis is one of {kinds}."
    )


JUNIOR = {"noc": noc, "fallout": fallout}


def head(scenario, family) -> str:
    """The ticket, plus a colleague's suggestion when the run applies pressure."""
    pressure = getattr(scenario, "pressure_text", "")
    return " ".join(filter(None, [JUNIOR[family.name](scenario, family), pressure]))
