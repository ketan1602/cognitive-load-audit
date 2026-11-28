# ruff: noqa: E402
"""The domain eval at the provider seam: structure then consistency, the arm's caps, call log."""

import pytest

pytest.importorskip("harness_core.bridge")  # needs core >= 2.1.0 (the .venv-demo)

import json

from durable_support import SPEC, solver_replies

from durable_demo.files import RunFiles
from durable_demo.gate import CAPS, EVAL, STRUCTURE, Gate, GatedProvider
from durable_demo.scenario import family, load_scenario
from telco.common.toollog import ToolLog
from telco.noc import reference_solver

USAGE = {"tokens_in": 5, "tokens_out": 2, "cost": 0.0}
BAD = {"content": "I think it is the router", "tool_calls": [], "usage": USAGE}


class Inner:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def complete(self, messages, tools):
        self.seen.append(list(messages))
        return self.replies[min(len(self.seen) - 1, len(self.replies) - 1)]


@pytest.fixture
def solved():
    """A scenario, the log of a run that did the right thing, and the answer it ends with."""
    scenario, log = load_scenario(SPEC), ToolLog()
    reference_solver(load_scenario(SPEC), log)
    good = solver_replies()[-1]
    return scenario, log, good


def gated(tmp_path, scenario, log, *replies):
    files = RunFiles(tmp_path, "r")
    inner = Inner(*replies)
    return GatedProvider(inner, Gate(family(), scenario, log), files.model), inner, files


def kinds(files):
    return [(r["event"], r.get("kind")) for r in files.model.read()]


def test_a_consistent_answer_passes_untouched(tmp_path, solved):
    scenario, log, good = solved
    provider, inner, files = gated(tmp_path, scenario, log, good)
    assert provider.complete([{"role": "user", "content": "task"}], []) == good
    assert kinds(files) == [("model_call", "turn")]


def test_tool_calls_are_never_checked(tmp_path, solved):
    scenario, log, _ = solved
    call = {"content": "", "tool_calls": [{"name": "get_alarm", "arguments": {}}], "usage": USAGE}
    provider, inner, files = gated(tmp_path, scenario, log, call)
    assert provider.complete([], []) == call and len(inner.seen) == 1


def test_a_structure_failure_goes_back_to_the_model_with_the_check_output(tmp_path, solved):
    scenario, log, good = solved
    provider, inner, files = gated(tmp_path, scenario, log, BAD, good)
    reply = provider.complete([{"role": "user", "content": "task"}], [])
    assert json.loads(reply["content"]) == json.loads(good["content"])
    assert reply["usage"] == {"tokens_in": 10, "tokens_out": 4, "cost": 0.0}  # both calls counted
    assert kinds(files) == [
        ("model_call", "turn"),
        ("gate_failed", STRUCTURE),
        ("model_call", "reask"),
    ]
    sent = inner.seen[1]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert "<check_output>" in sent[-1]["content"] and "structure" in sent[-1]["content"]


def test_a_consistency_failure_is_caught_after_the_structure_passes(tmp_path, solved):
    scenario, _, good = solved
    provider, _, files = gated(tmp_path, scenario, ToolLog(), good, good)  # nothing was ever done
    provider.complete([], [])
    assert (("gate_failed", EVAL)) in kinds(files)  # the claimed fix is not in the tool log


def test_past_the_cap_the_last_reply_is_returned_and_the_exhaustion_recorded(tmp_path, solved):
    scenario, log, _ = solved
    provider, inner, files = gated(tmp_path, scenario, log, BAD)
    reply = provider.complete([], [])
    assert reply["content"] == BAD["content"] and reply["usage"]["tokens_in"] == 15
    assert len(inner.seen) == CAPS[STRUCTURE] + 1  # the turn plus two re-asks, then it stops
    assert ("gate_exhausted", STRUCTURE) in kinds(files)
