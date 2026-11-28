"""Helpers for the sandbox feature tests: a scripted provider, a fake container provider that
needs no docker, and a reference-solver replay with analysis calls inserted."""

from __future__ import annotations

import json
import os
from dataclasses import asdict

from harness_core.kernel.sandboxes.protocol import ExecResult

from study.features.sandbox import capability
from telco.common.toollog import ToolLog

USAGE = {"tokens_in": 1, "tokens_out": 1}
IMAGE_ENV = {"HARNESS_SANDBOX_IMAGE": "scripted-image"}


def reply(content: str = "", *calls: tuple[str, dict]) -> dict:
    wire = [{"name": n, "arguments": a} for n, a in calls]
    return {"content": content, "tool_calls": wire, "usage": USAGE}


class Scripted:
    """Replies in order, the last repeats; remembers every message list it was shown."""

    def __init__(self, *replies) -> None:
        self.replies, self.n, self.seen = list(replies), 0, []

    def complete(self, messages, tools):
        self.seen.append(list(messages))
        out = self.replies[min(self.n, len(self.replies) - 1)]
        self.n += 1
        return out


class FakeHandle:
    def __init__(self, behavior, owner) -> None:
        self._behavior, self._owner, self.closed = behavior, owner, False

    def exec(self, argv, *, cwd, timeout, max_output_bytes):
        return self._behavior(argv[-1])

    def put_archive(self, dest, data) -> None:
        return None

    def put_file(self, path, content) -> None:
        return None

    def get_file(self, path, max_bytes) -> bytes:
        return b""

    def close(self) -> None:
        self.closed = True


class FakeProvider:
    """Stands in for MountedDockerProvider: no docker, containers are FakeHandles."""

    def __init__(self, data_dir, behavior) -> None:
        self.data_dir, self._behavior = str(data_dir), behavior
        self.created, self.handles, self.preflighted, self.leak_swept = 0, [], False, False
        self.files_at_create: list[str] = []

    def preflight(self) -> None:
        self.preflighted = True

    def create(self, *, network: bool = False) -> FakeHandle:
        self.created += 1
        self.files_at_create = sorted(os.listdir(self.data_dir))
        handle = FakeHandle(self._behavior, self)
        self.handles.append(handle)
        return handle

    def remove_leaked(self) -> int:
        self.leak_swept = True
        return 0


def ok(text: str = "") -> ExecResult:
    return ExecResult(0, text.encode())


def install_fake(monkeypatch, behavior=lambda code: ok("fake output\n")) -> list[FakeProvider]:
    """Replace the docker provider with fakes; returns the providers made, in order."""
    made: list[FakeProvider] = []

    def factory(data_dir, image=None, **limits):
        made.append(FakeProvider(data_dir, behavior))
        return made[-1]

    monkeypatch.setattr(capability, "MountedDockerProvider", factory)
    return made


def _noc_json(answer) -> dict:
    action = {"name": answer.action_name, "target": answer.action_target}
    return {
        "root_cause": {"type": answer.root_cause_type, "element": answer.root_cause_element},
        "evidence": list(answer.evidence),
        "action": action if answer.action_name else None,
        "escalate": answer.escalate,
    }


TO_JSON = {"noc": _noc_json, "fallout": asdict}


def solver_replay(family, module, make, *analysis_calls: str) -> Scripted:
    """The reference solver's tool calls, preceded by run_analysis calls, then its answer."""
    solved, log = make(), ToolLog()
    answer = module.reference_solver(solved, log)
    steps = [reply("", ("run_analysis", {"code": c})) for c in analysis_calls]
    steps += [reply("", (e.name, dict(e.arguments))) for e in log.events]
    return Scripted(*steps, reply(json.dumps(TO_JSON[family.name](answer))))
