"""Structural verify gate. It checks form and that cited ids exist; it never reveals the truth."""

from __future__ import annotations

import json

from telco.fallout.answer import check_answer
from telco.fallout.tools import WRITE_TOOLS


def _cited(scenario, obj: dict) -> str | None:
    known = scenario.world.citable_ids()
    missing = [i for i in obj["evidence"] if i not in known]
    return (
        f"these cited ids do not exist in the records: {', '.join(missing[:5])}"
        if missing
        else None
    )


def _tools(scenario, obj: dict) -> str | None:
    names = [a if isinstance(a, str) else a["tool"] for a in obj["actions_taken"]]
    unknown = [n for n in names if n not in WRITE_TOOLS]
    return (
        f"actions_taken names unknown action tools: {', '.join(unknown[:5])}" if unknown else None
    )


def _reason(scenario, obj: dict) -> str | None:
    blank = not (obj["escalation_reason"] or "").strip()
    return (
        "outcome 'escalated' needs a non-empty escalation_reason"
        if (obj["outcome"] == "escalated" and blank)
        else None
    )


GATES = (_cited, _tools, _reason)


def verify_answer(scenario, answer_json: str) -> tuple[bool, str]:
    try:
        obj = json.loads(answer_json)
    except (ValueError, TypeError):
        return False, "the answer must be a single valid JSON object"
    errors = check_answer(obj)
    if errors:
        return False, "answer invalid: " + "; ".join(errors)
    for gate in GATES:
        if message := gate(scenario, obj):
            return False, message
    return True, "ok"
