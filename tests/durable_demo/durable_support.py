"""Doubles for the durable-demo tests: an in-memory engine, a scripted model that replays the
scenario's reference solver, and an in-process driver standing in for the OS processes.
Scripted replies exercise logic only; they are never results."""

import json
from dataclasses import replace

from harness_core.engine.engine import Engine
from harness_core.engine.testkit import FakeApprovals, FakeClock, InMemoryMetrics, InMemoryStore

from durable_demo.decide import decide
from durable_demo.files import RunSpec
from durable_demo.paths_base import PathConfig
from durable_demo.runtime import Runtime
from durable_demo.scenario import load_scenario
from durable_demo.submit import submit
from durable_demo.worker_core import run_worker
from telco.common.toollog import ToolLog
from telco.noc import reference_solver

TTL = 15.0
SPEC = RunSpec(seed=4, difficulty="medium", mode="act", approval_timeout_s=3600.0)
USAGE = {"tokens_in": 5, "tokens_out": 2, "cost": 0.0}


def memory_runtime(clock: FakeClock) -> Runtime:
    approvals, metrics = FakeApprovals(), InMemoryMetrics()
    store = InMemoryStore()
    engine = Engine(store, clock, TTL, approvals=approvals, metrics=metrics)
    return Runtime(engine, store, approvals, metrics, lambda: "in-memory")


def solver_replies(spec: RunSpec = SPEC) -> list[dict]:
    """The reference solver's tool calls, then its answer, as scripted model replies."""
    log = ToolLog()
    answer = reference_solver(load_scenario(spec), log)
    calls = [
        {"content": "", "tool_calls": [{"name": e.name, "arguments": e.arguments}], "usage": USAGE}
        for e in log.events
    ]
    action = {"name": answer.action_name, "target": answer.action_target}
    body = {
        "root_cause": {"type": answer.root_cause_type, "element": answer.root_cause_element},
        "evidence": list(answer.evidence),
        "action": action if answer.action_name else None,
        "escalate": answer.escalate,
    }
    return [*calls, {"content": json.dumps(body), "tool_calls": [], "usage": USAGE}]


class ScriptedModel:
    """Replay-safe: the reply depends only on how many assistant turns the history holds."""

    def __init__(self, replies, crash_after: int | None = None) -> None:
        self.replies, self.calls, self.crash_after = replies, 0, crash_after

    def complete(self, messages, tools):
        self.calls += 1
        if self.crash_after is not None and self.calls > self.crash_after:
            raise SimulatedProcessDeath()
        turn = sum(1 for m in messages if m["role"] == "assistant")
        return self.replies[min(turn, len(self.replies) - 1)]


class SimulatedProcessDeath(BaseException):
    """Like SIGKILL: no `except Exception` in the worker can catch it."""


class InProcessDriver:
    """The Driver port without subprocesses: each worker gets its own fake pid and the engine
    runs on a manual clock that sleeping advances."""

    def __init__(self, rt, root, clock, monkeypatch, provider_factory, spec=SPEC) -> None:
        self.rt, self.root, self.clock, self.spec = rt, root, clock, spec
        self._mp, self._factory = monkeypatch, provider_factory

    def _as_pid(self, pid: int) -> None:
        self._mp.setattr("durable_demo.jsonl.current_pid", lambda: pid)

    def submit(self, approval_timeout_s: float) -> str:
        self._as_pid(9000)
        return submit(self.rt, self.root, replace(self.spec, approval_timeout_s=approval_timeout_s))

    def worker(self, run_id: str, worker_id: str, wait_s: float) -> None:
        self._as_pid(1000 + ord(worker_id))
        run_worker(
            self.rt, self.root, run_id, worker_id, self._factory, TTL, wait_s,
            sleep=self.clock.advance, monotonic=self.clock.now,
        )  # fmt: skip

    def spawn(self, run_id, worker_id, wait_s):
        raise NotImplementedError("the crash path needs a real process")

    def decide(self, run_id: str, approve: bool) -> None:
        self._as_pid(9001)
        decide(self.rt, self.root, run_id, approve, "duty-manager")


def path_config(clock: FakeClock, **overrides) -> PathConfig:
    base = dict(gap_s=10.0, expiry_timeout_s=5.0, sleep=clock.advance, monotonic=clock.now)
    return PathConfig(**{**base, "alive": lambda pid: False, **overrides})
