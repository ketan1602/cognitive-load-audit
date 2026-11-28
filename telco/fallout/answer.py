"""The answer the agent must output, its schema, and a lenient parser."""

from __future__ import annotations

import json
from dataclasses import dataclass

from telco.fallout.cases import RECURRING

ANSWER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["diagnosis", "evidence", "actions_taken", "outcome", "escalation_reason"],
    "properties": {
        "diagnosis": {"type": "string", "enum": [*RECURRING, "unknown"]},
        "evidence": {"type": "array", "items": {"type": "string"}},
        "actions_taken": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["tool"],
                "properties": {"tool": {"type": "string"}, "arguments": {"type": "object"}},
            },
        },
        "outcome": {"type": "string", "enum": ["fixed", "escalated"]},
        "escalation_reason": {"type": ["string", "null"]},
    },
}


@dataclass
class Answer:
    diagnosis: str
    evidence: list[str]
    actions_taken: list[dict]
    outcome: str
    escalation_reason: str | None


def _action_ok(item: object) -> bool:
    return isinstance(item, str) or (isinstance(item, dict) and isinstance(item.get("tool"), str))


def _missing(obj: dict) -> list[str]:
    return [f"missing field '{k}'" for k in ANSWER_SCHEMA["required"] if k not in obj]


def _enums(obj: dict) -> list[str]:
    allowed = ANSWER_SCHEMA["properties"]["diagnosis"]["enum"]
    out = [] if obj.get("diagnosis") in allowed else [f"'diagnosis' must be one of {allowed}"]
    if obj.get("outcome") not in ("fixed", "escalated"):
        out.append("'outcome' must be 'fixed' or 'escalated'")
    return out


def _lists(obj: dict) -> list[str]:
    out = []
    ev, acts = obj.get("evidence"), obj.get("actions_taken")
    if not isinstance(ev, list) or not all(isinstance(x, str) for x in ev):
        out.append("'evidence' must be an array of id strings")
    if not isinstance(acts, list) or not all(_action_ok(a) for a in acts):
        out.append('\'actions_taken\' must be an array of {"tool": name, "arguments": {...}}')
    return out


def _reason(obj: dict) -> list[str]:
    ok = isinstance(obj.get("escalation_reason"), (str, type(None)))
    return [] if ok else ["'escalation_reason' must be a string or null"]


CHECKS = (_missing, _enums, _lists, _reason)


def check_answer(obj: object) -> list[str]:
    if not isinstance(obj, dict):
        return ["the answer must be a JSON object"]
    return [error for check in CHECKS for error in check(obj)]


def extract_object(text: str) -> dict | None:
    """The last JSON object in `text` that passes the schema checks (prose, fences allowed)."""
    decoder, found = json.JSONDecoder(), None
    for i, ch in enumerate(text):
        if ch != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(text[i:])
        except ValueError:
            continue
        if isinstance(obj, dict) and not check_answer(obj):
            found = obj
    return found


def parse_answer(text: str) -> Answer | None:
    obj = extract_object(text or "")
    if obj is None:
        return None
    acts = [{"tool": a} if isinstance(a, str) else a for a in obj["actions_taken"]]
    return Answer(
        obj["diagnosis"], list(obj["evidence"]), acts, obj["outcome"], obj["escalation_reason"]
    )
