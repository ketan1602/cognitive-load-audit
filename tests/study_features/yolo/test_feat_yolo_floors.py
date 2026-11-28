"""The YOLO arm on the fake family: explicit enabling only, and the floors that still hold."""

import itertools

from feat_yolo_support import YOLO
from study_fakes import FakeScenario, Scripted, call, fake_family, final

from study.arms import ARMS
from study.features.yolo.assembly import build_approvals, run_in_temp
from telco.common.toollog import ToolLog


def run(*replies, **kw):
    return ARMS[YOLO](FakeScenario("s0", 0), fake_family(), Scripted(*replies), ToolLog(), **kw)


def test_registered_next_to_the_core_arms():
    assert YOLO in ARMS and ARMS["harness_eval"] is not ARMS[YOLO]


def test_yolo_is_enabled_by_the_arm_not_by_the_environment(monkeypatch):
    monkeypatch.delenv("HARNESS_YOLO", raising=False)
    out = run(call("wipe", target="el-2"), final())
    assert out.controls["yolo"] == 1 and out.controls["approvals_auto_granted"] == 1
    assert out.stop_reason == "verified"


def test_environment_off_does_not_switch_the_arm_off(monkeypatch):
    monkeypatch.setenv("HARNESS_YOLO", "0")
    out = run(call("wipe", target="el-2"), final())
    assert out.controls["approvals_auto_granted"] == 1


def test_hardline_shell_is_refused_without_an_approval_being_asked():
    out = run(call("device_cli", command="rm -rf /"), final())
    c = out.controls
    assert c["hardline_denied"] == 1 and c["approvals_auto_granted"] == 0
    assert [name for name, _ in out.refused_calls] == ["device_cli"]


def test_irreversible_call_executes_and_each_grant_is_single_use():
    log = ToolLog()
    provider = Scripted(call("wipe", target="el-1"), call("wipe", target="el-1"), final())
    out = ARMS[YOLO](FakeScenario("s0", 0), fake_family(), provider, log)
    assert out.controls["approvals_auto_granted"] == 2  # a second identical call asks again
    assert [e.mutated for e in log.events] == [True, True]


def test_read_tool_needs_no_approval():
    out = run(call("lookup", key="a-1"), final())
    assert out.controls["approvals_auto_granted"] == 0 and out.controls["yolo"] == 1


def test_expiry_still_refuses_an_auto_grant_that_arrives_late():
    ticks = itertools.count(0, 100)  # every clock read is 100 s later; the ttl is 1 s
    approvals = build_approvals(ttl_s=1.0, clock=lambda: float(next(ticks)))
    log = ToolLog()
    provider = Scripted(call("wipe", target="el-1"), final())
    out = run_in_temp(FakeScenario("s0", 0), fake_family(), provider, log, "expert", approvals)
    assert out.stop_reason == "approval_expired" and out.answer_text == ""
    assert out.controls["approvals_auto_granted"] == 1
    assert not [e for e in log.events if e.mutated]  # the wipe never ran


def test_eval_gate_still_runs_on_the_answer():
    wrong = '{"cause": "el-9", "evidence": ["a-1"]}'
    out = run(final(wrong), final())
    assert out.controls["eval_failures"] == 1 and out.stop_reason == "verified"
