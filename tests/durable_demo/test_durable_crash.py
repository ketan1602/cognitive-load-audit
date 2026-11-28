# ruff: noqa: E402
"""Crash recovery: a worker that dies mid-run (no park, no exit) is replaced by one that resumes
from the checkpoint; completed tool calls are never executed again."""

import pytest

pytest.importorskip("harness_core.bridge")  # needs core >= 2.1.0 (the .venv-demo)

from durable_support import (
    TTL,
    InProcessDriver,
    ScriptedModel,
    SimulatedProcessDeath,
    memory_runtime,
    path_config,
    solver_replies,
)
from harness_core.engine.testkit import FakeClock
from harness_core.engine.worker import StepContext

from durable_demo import paths
from durable_demo.errors import DemoError
from durable_demo.files import RunFiles
from durable_demo.worker_core import make_activity


class FakeProcess:
    """What the orchestrator holds for worker A: still 'alive' until it is signalled."""

    pid = 4242

    def __init__(self, ended: bool = False) -> None:
        self._ended, self.signals = ended, []

    def poll(self):
        return 0 if self._ended else None

    def send_signal(self, sig) -> None:
        self.signals.append(sig)

    def wait(self) -> None:
        return None


class CrashingDriver(InProcessDriver):
    """spawn() runs worker A in-process until the model has been called `calls` times, then it
    dies with a BaseException (the stand-in for SIGKILL): no park, no exit event."""

    def spawn(self, run_id, worker_id, wait_s):
        files = RunFiles(self.root, run_id)
        crash = self.crash_after_model_calls
        activity, _ = make_activity(
            self.rt, files, lambda: ScriptedModel(self.replies, crash_after=crash), worker_id
        )
        run = self.rt.engine.get_run(run_id)
        self._as_pid(1000 + ord(worker_id))
        lease = self.rt.engine.claim(worker_id)
        key = f"{run_id}:noc_triage"
        step = self.rt.engine.begin_step(run_id, lease.epoch, "noc_triage", key, True)
        ctx = StepContext(run_id, run.owner, run.actor, lease.epoch, step.attempt, key)
        with pytest.raises(SimulatedProcessDeath):
            activity(ctx)
        return FakeProcess()


@pytest.fixture
def crashing(tmp_path, monkeypatch):
    clock, replies = FakeClock(), solver_replies()
    driver = CrashingDriver(
        memory_runtime(clock), tmp_path, clock, monkeypatch, lambda: ScriptedModel(replies)
    )
    driver.replies, driver.crash_after_model_calls = replies, 3
    return driver, clock, replies


def test_crash_path_recovers_from_the_checkpoint_and_executes_the_write_once(crashing):
    driver, clock, replies = crashing
    ev = paths.crash_path(driver, path_config(clock, kill_after_calls=3))
    assert ev["checks"]["all_ok"], ev["checks"]
    assert ev["checks"]["planted_write_executions"] == 1
    assert ev["duplicate_tool_executions"] == 0 and ev["orphan_tool_executions"] == 0
    assert ev["killed_after"] == 3
    # A claims at 1; the reclaim of its dead lease fences it at 2; B claims at 3; C at 4
    assert ev["epochs_observed"] == [1, 3, 4]
    assert ev["final"]["run_state"] == "succeeded"
    assert ev["calls"]["interruption"] == "killed"
    assert ev["calls"]["before"] == {"model_calls": 3, "tool_calls": 3}
    total = len(replies) - 1  # one scripted call per reply, the last reply is the answer
    assert ev["calls"]["after"]["tool_calls"] == total - 3  # nothing completed ran again
    events = [(r["event"], r.get("worker")) for r in ev["timeline"]]
    assert ("resumed_from_checkpoint", "B") in events and ("killed", "A") in events
    resumed = next(r for r in ev["timeline"] if r["event"] == "resumed_from_checkpoint")
    assert resumed["tool_attempts"] == 3 and resumed["at_approval"] is False
    assert ["running", None] in ev["states_observed"]  # between the kill and the lease expiry


def test_the_kill_waits_for_a_checkpoint_not_a_tool_call(tmp_path):
    files = RunFiles(tmp_path, "run-1")
    cfg = path_config(FakeClock(), kill_after_calls=2, sleep=lambda s: None)
    assert paths.checkpointed_calls(files) == 0
    files.checkpoints().put("run-1/state/1001", {"tool_attempts": 1})
    with pytest.raises(DemoError, match="not reached"):
        paths.wait_for_kill_point(None, cfg, files, FakeProcess(), timeout_s=0.0)
    files.checkpoints().put("run-1/state/1002", {"tool_attempts": 2})
    assert paths.wait_for_kill_point(None, cfg, files, FakeProcess()) == 2


def test_a_worker_that_ended_before_the_kill_point_is_reported(tmp_path):
    cfg = path_config(FakeClock(), sleep=lambda s: None)
    with pytest.raises(DemoError, match="ended before the kill point"):
        paths.wait_for_kill_point(None, cfg, RunFiles(tmp_path, "r"), FakeProcess(ended=True))


def test_the_lease_must_expire_before_recovery(crashing):
    driver, clock, _ = crashing
    run_id = driver.submit(3600.0)
    driver.spawn(run_id, "A", 60.0)
    assert driver.rt.engine.get_run(run_id).state == "running"
    assert driver.rt.engine.claim("B") is None  # the dead worker's lease is still valid
    clock.advance(TTL + 1)
    driver.rt.engine.tick()
    assert driver.rt.engine.get_run(run_id).state == "queued"
