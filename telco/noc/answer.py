"""The answer contract: schema, lenient extraction of the JSON object, and coercion."""

from __future__ import annotations

import json

from telco.noc.truth import Answer

ROOT_CAUSE_TYPES = ("link_cut", "bad_config", "power_failure", "capacity_exhaustion")
ACTION_NAMES = ("rollback_change", "reroute_traffic", "restart_element")

ANSWER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["root_cause", "evidence", "action", "escalate"],
    "properties": {
        "root_cause": {
            "type": "object",
            "required": ["type", "element"],
            "properties": {
                "type": {"type": "string", "enum": list(ROOT_CAUSE_TYPES)},
                "element": {"type": "string"},
            },
        },
        "evidence": {"type": "array", "items": {"type": "string"}},
        "action": {
            "type": ["object", "null"],
            "required": ["name", "target"],
            "properties": {
                "name": {"type": "string", "enum": list(ACTION_NAMES)},
                "target": {"type": "string"},
            },
        },
        "escalate": {"type": "boolean"},
    },
}


def _objects(text: str) -> list[dict]:
    decoder, found, pos = json.JSONDecoder(), [], text.find("{")
    while pos != -1:
        try:
            value, end = decoder.raw_decode(text, pos)
        except ValueError:
            pos = text.find("{", pos + 1)
            continue
        if isinstance(value, dict):
            found.append(value)
        pos = text.find("{", end)
    return found


def _strings(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def _coerce(data: dict) -> Answer | None:
    cause, action = data.get("root_cause"), data.get("action")
    if not isinstance(cause, dict) or not _strings(data.get("evidence")):
        return None
    if not all(isinstance(cause.get(k), str) for k in ("type", "element")):
        return None
    if not isinstance(data.get("escalate"), bool):
        return None
    if action is not None and not (
        isinstance(action, dict) and all(isinstance(action.get(k), str) for k in ("name", "target"))
    ):
        return None
    name = action["name"] if action else None
    target = action["target"] if action else None
    return Answer(
        cause["type"], cause["element"], tuple(data["evidence"]), name, target, data["escalate"]
    )


def parse_answer(text: str) -> Answer | None:
    """The last well-formed answer object in the text (plain, fenced or surrounded by prose)."""
    for data in reversed(_objects(text or "")):
        if (answer := _coerce(data)) is not None:
            return answer
    return None
