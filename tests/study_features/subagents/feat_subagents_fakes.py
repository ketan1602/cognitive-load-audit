"""Thread-safe scripted providers for the subagents feature tests. Logic only, never results."""

from __future__ import annotations

import json
import re
import threading
import time
from collections import Counter

from study.features.subagents.domains import domain_view, members
from study.features.subagents.meter import MeteredProvider
from telco import noc
from telco.common.toollog import ToolLog

USAGE = {"tokens_in": 10, "tokens_out": 5, "cost": 0.0}
LAYER = re.compile(r"for the (\w+) layer")


def reply(content: str = "", calls: tuple = ()) -> dict:
    wire = [{"name": n, "arguments": a} for n, a in calls]
    return {"content": content, "tool_calls": wire, "usage": USAGE}


def scenario(seed: int = 0, difficulty: str = "easy", mode: str = "act"):
    return noc.generate(seed, difficulty, mode=mode)


def finding_json(world, domain: str, element="member") -> str:
    view = domain_view(world, domain)
    ids = [a.id for a in view.alarms[:2]]
    first = sorted(members(world, domain))[0] if element == "member" else element
    return json.dumps({"suspected_element": first, "evidence": ids, "confidence": "high"})


class RoutedProvider:
    """Children are told apart from the parent by their system message."""

    def __init__(self, world, parent=(), behaviour=None, delay: float = 0.0) -> None:
        self.world, self.delay = world, delay
        self._parent, self._behaviour = list(parent), behaviour or {}
        self._lock, self.parent_calls = threading.Lock(), 0
        self.child_calls: Counter[str] = Counter()
        self.seen: list = []

    def _child(self, messages) -> dict:
        domain = LAYER.search(messages[0]["content"]).group(1)
        step = sum(1 for m in messages if m["role"] == "assistant")
        with self._lock:
            self.child_calls[domain] += 1
        time.sleep(self.delay)
        return self._behaviour.get(domain, self.good)(domain, step)

    def good(self, domain: str, step: int) -> dict:
        if step == 0:
            return reply(calls=((f"{domain}_query_alarms", {}),))
        return reply(finding_json(self.world, domain))

    def complete(self, messages, tools):
        if messages and messages[0].get("role") == "system":
            return self._child(messages)
        with self._lock:
            self.seen.append(list(messages))
            index = min(self.parent_calls, len(self._parent) - 1)
            self.parent_calls += 1
        return self._parent[index]


def endless(domain: str, step: int) -> dict:
    return reply(calls=((f"{domain}_query_alarms", {"page": step + 1}),))


def failing(domain: str, step: int) -> dict:
    raise RuntimeError("provider down")


def delegation(world, provider, tools=None, steps: int = 0, log=None):
    """A Delegation over real tools; `steps` pre-loads the parent's consumption."""
    from study.features.subagents.delegate import Delegation

    log = log if log is not None else ToolLog()
    tools = tools if tools is not None else scenario_tools(world, log)
    meter = MeteredProvider(provider)
    meter.steps = steps
    return Delegation(world, tools, log, provider, meter), log


def scenario_tools(world, log):
    from telco.noc.tools import build_tools

    return build_tools(world, log)
