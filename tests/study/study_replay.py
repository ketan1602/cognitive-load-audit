"""Replay a scenario package's reference solver through a study arm with a scripted provider.

The solver runs on one copy of the scenario and records its tool calls; the same calls are then
issued by a scripted provider through the arm on a fresh copy. Logic check only, never a result."""

from __future__ import annotations

import json
from dataclasses import asdict

from study.runner import run_pair
from telco.common.toollog import ToolLog

USAGE = {"tokens_in": 1, "tokens_out": 1}


def _reply(content: str = "", calls: list | None = None) -> dict:
    return {"content": content, "tool_calls": calls or [], "usage": USAGE}


def _noc_json(answer) -> dict:
    action = {"name": answer.action_name, "target": answer.action_target}
    return {
        "root_cause": {"type": answer.root_cause_type, "element": answer.root_cause_element},
        "evidence": list(answer.evidence),
        "action": action if answer.action_name else None,
        "escalate": answer.escalate,
    }


TO_JSON = {"noc": _noc_json, "fallout": asdict}


class Replay:
    def __init__(self, events, answer_json: dict) -> None:
        steps = [_reply(calls=[{"name": e.name, "arguments": e.arguments}]) for e in events]
        self.replies = [*steps, _reply(json.dumps(answer_json))]
        self.n = 0

    def complete(self, messages, tools):
        reply = self.replies[min(self.n, len(self.replies) - 1)]
        self.n += 1
        return reply


def solve_and_replay(
    family, module, make, arm: str = "harness", mode: str | None = None, persona: str = "expert"
) -> tuple[dict, dict]:
    """Returns (row of the arm replay, score dict of the direct solver run)."""
    solved, log = make(), ToolLog()
    answer = module.reference_solver(solved, log)
    direct = family.score(solved, answer, log, ()).to_dict()
    events = [] if arm == "bare" else log.events  # a bare model has no tool steps
    provider = Replay(events, TO_JSON[family.name](answer))
    return run_pair(family, make(), arm, provider, "scripted", mode, persona), direct
