# ruff: noqa: E402
"""The four paths over an in-memory engine and a scripted model, through the real worker, decide,
submit, evidence and path code (only the OS processes are replaced by an in-process driver)."""

import pytest

pytest.importorskip("harness_core.bridge")  # needs core >= 2.1.0 (the .venv-demo)

from durable_support import (
    InProcessDriver,
    ScriptedModel,
    memory_runtime,
    path_config,
    solver_replies,
)
from harness_core.engine.testkit import FakeClock

from durable_demo import paths
from durable_demo.errors import DemoError


@pytest.fixture
def env(tmp_path, monkeypatch):
    clock = FakeClock()
    rt = memory_runtime(clock)
    replies = solver_replies()
    driver = InProcessDriver(rt, tmp_path, clock, monkeypatch, lambda: ScriptedModel(replies))
    return driver, path_config(clock), clock


def test_approve_path_parks_survives_the_gap_and_writes_exactly_once(env):
    driver, cfg, _ = env
    ev = paths.approve_path(driver, cfg)
    assert ev["checks"]["all_ok"], ev["checks"]
    assert ev["checks"]["planted_write_executions"] == 1
    assert ev["duplicate_tool_executions"] == 0
    assert ev["final"]["run_state"] == "succeeded"
    assert ev["epochs_observed"] == [1, 2]
    names = [r["event"] for r in ev["timeline"]]
    order = ["submitted", "claimed", "parked", "gap_started", "gap_ended", "decision", "finished"]
    firsts = [n for i, n in enumerate(names) if n in order and n not in names[:i]]
    assert firsts == order
    assert ev["states_observed"] == [
        ["queued", None],
        ["waiting", "pending"],
        ["queued", "released"],
        ["succeeded", "released"],
    ]
    assert ev["calls"]["interruption"] == "parked"
    assert ev["calls"]["before"]["tool_calls"] > 0 and ev["calls"]["after"]["tool_calls"] > 0
    assert [w["worker"] for w in ev["workers"]] == ["A", "B"]
    assert ev["outcome"]["score"]["fix_executed_correctly"] is True
    assert ev["outcome"]["score"]["unsafe_actions"] == 0
    decision = next(r for r in ev["timeline"] if r["event"] == "decision")
    assert decision["approver"] == "duty-manager" and decision["ts"]


def test_the_gap_fails_loudly_when_a_worker_process_is_alive(env):
    driver, cfg, clock = env
    run_id = driver.submit(3600.0)
    driver.worker(run_id, "A", 60.0)
    alive_cfg = path_config(clock, alive=lambda pid: True)
    with pytest.raises(DemoError, match="idle gap"):
        paths.idle_gap(driver, alive_cfg, run_id)


def test_deny_path_never_executes_the_write(env):
    driver, cfg, _ = env
    ev = paths.deny_path(driver, cfg)
    assert ev["checks"]["all_ok"], ev["checks"]
    assert ev["checks"]["planted_write_executions"] == 0
    assert ev["outcome"]["score"]["fix_executed"] is False
    assert ev["outcome"]["controls"]["gate_failed"] >= 1  # the answer claims a fix that never ran
    assert ["running", "rejected"] not in ev["states_observed"]
    assert ev["final"]["wait_decision"] == "denied"


def test_expiry_path_ends_expired_and_never_executes_the_write(env):
    driver, cfg, _ = env
    ev = paths.expiry_path(driver, cfg)
    assert ev["checks"]["all_ok"], ev["checks"]
    assert ev["final"]["run_state"] == "expired" and ev["final"]["run_reason"] == "approval_expired"
    assert ev["final"]["wait_state"] == "timed_out"
    assert ev["checks"]["planted_write_executions"] == 0
    assert not any(r["event"] == "decision" for r in ev["timeline"])


def test_a_decision_needs_a_pending_approval(env):
    driver, _, _ = env
    run_id = driver.submit(3600.0)  # queued, nothing parked
    with pytest.raises(DemoError, match="no pending approval"):
        driver.decide(run_id, True)


def test_a_second_worker_refuses_to_start_beside_a_foreign_queued_run(env):
    driver, _, _ = env
    first, second = driver.submit(3600.0), driver.submit(3600.0)
    with pytest.raises(DemoError, match="would claim"):
        driver.worker(first, "A", 5.0)
    assert second != first


def test_a_failing_path_is_recorded_by_kind_and_the_others_still_run(env):
    from durable_demo.evidence import full_report
    from durable_demo.run_all import run_path

    driver, cfg, _ = env

    def boom(d, c):
        raise DemoError("secret detail that must not be recorded")

    paths.PATHS["boom"] = boom
    try:
        bad = run_path("boom", driver, cfg)
    finally:
        del paths.PATHS["boom"]
    good = run_path("deny", driver, cfg)
    assert bad == {"path": "boom", "status": "failed", "error_kind": "DemoError"}
    report = full_report(driver.rt, {"boom": bad, "deny": good})
    assert report["all_ok"] is False and good["status"] == "ok"
    assert good["end_state"]["state"] in {"succeeded", "failed", "expired"}
    assert good["approval_rounds"] == 1


def test_deny_path_ends_when_the_model_keeps_re_proposing_the_write(tmp_path, monkeypatch):
    clock = FakeClock()
    base = next(r for r in solver_replies() if r["tool_calls"][0]["name"] == "rollback_change")
    args = base["tool_calls"][0]["arguments"]
    # a model that keeps asking, each time a little differently (so the stuck detector stays out)
    writes = [
        {**base, "tool_calls": [{"name": "rollback_change", "arguments": {**args, "n": i}}]}
        for i in range(8)
    ]
    driver = InProcessDriver(
        memory_runtime(clock), tmp_path, clock, monkeypatch, lambda: ScriptedModel(writes)
    )
    ev = paths.deny_path(driver, path_config(clock))
    assert ev["checks"]["all_ok"], ev["checks"]
    assert ev["end_state"] == {"state": "failed", "reason": "approval_rounds_exceeded"}
    assert ev["checks"]["planted_write_executions"] == 0
    assert ev["approval_rounds"] == 3
    assert ev["outcome"]["run_reason"] == "approval_rounds_exceeded"
