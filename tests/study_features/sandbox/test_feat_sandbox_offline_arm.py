"""Offline tests: the tool, the counters and the arm through the real kernel loop, with a fake
container provider. Logic only."""

from __future__ import annotations

import json

from feat_sandbox_helpers import IMAGE_ENV, Scripted, install_fake, ok, reply, solver_replay
from harness_core.kernel.sandboxes import SandboxTimeout
from harness_core.kernel.sandboxes.protocol import ExecResult

from study.arms import ARMS
from study.families import get_family
from study.features.sandbox import capability
from study.features.sandbox.arm import ARM_NAME
from study.features.sandbox.config import settings_from_env
from study.features.sandbox.tool import RunAnalysis
from study.runner import run_pair
from telco import fallout, noc


def test_tool_is_a_read_tool_that_names_the_files(tmp_path, monkeypatch):
    install_fake(monkeypatch)
    scenario = noc.generate(0, "easy", "act")
    settings = settings_from_env(IMAGE_ENV)
    with capability.open_analysis(scenario, "noc", settings) as analysis:
        tool = RunAnalysis(analysis, settings.timeout)
    spec = tool.spec()["function"]
    assert tool.name == "run_analysis" and tool.risk.value == "read"
    assert "alarms.csv" in spec["description"] and "/data" in spec["description"]
    assert "no network" in spec["description"] and spec["parameters"]["required"] == ["code"]


def test_container_is_lazy_reused_and_removed(monkeypatch):
    made = install_fake(monkeypatch)
    scenario = noc.generate(0, "easy", "act")
    with capability.open_analysis(scenario, "noc", settings_from_env(IMAGE_ENV)) as analysis:
        assert made[0].preflighted and made[0].created == 0  # nothing started yet
        assert analysis.controls()["sandbox_reused"] is False
        assert "fake output" in analysis.run("print(1)")
        analysis.run("print(2)")
        c = analysis.controls()
        assert (c["sandbox_runs"], c["sandbox_containers"], c["sandbox_reused"]) == (2, 1, True)
        assert made[0].files_at_create == [
            "alarms.csv",
            "changes.csv",
            "elements.csv",
            "windows.csv",
        ]
    assert made[0].handles[0].closed and made[0].leak_swept


def test_errors_timeouts_and_a_fresh_container_after_a_timeout(monkeypatch):
    def behavior(code):
        if code == "boom":
            return ExecResult(1, b"", b"Traceback")
        if code == "hang":
            raise SandboxTimeout("slow")
        return ok("fine\n")

    made = install_fake(monkeypatch, behavior)
    scenario = noc.generate(0, "easy", "act")
    with capability.open_analysis(scenario, "noc", settings_from_env(IMAGE_ENV)) as analysis:
        assert "exit_code: 1" in analysis.run("boom")
        assert "timed out" in analysis.run("hang")
        assert "fine" in analysis.run("ok")
        c = analysis.controls()
    assert (c["sandbox_runs"], c["sandbox_errors"], c["sandbox_timeouts"]) == (3, 1, 1)
    assert c["sandbox_containers"] == 2 and c["sandbox_infra_errors"] == 0
    assert all(h.closed for h in made[0].handles)


def test_output_is_capped_and_counted(monkeypatch):
    install_fake(monkeypatch, lambda code: ok("x" * 50_000))
    scenario = noc.generate(0, "easy", "act")
    with capability.open_analysis(scenario, "noc", settings_from_env(IMAGE_ENV)) as analysis:
        text = analysis.run("print('x' * 50000)")
        chars = analysis.controls()["analysis_output_chars"]
    assert len(text) < capability.STDOUT_CAP + 500 and "[truncated" in text and chars == len(text)


def test_arm_through_the_loop_for_both_families(monkeypatch):
    install_fake(monkeypatch, lambda code: ok("ALARMS 2500\n"))
    monkeypatch.setenv("HARNESS_SANDBOX_IMAGE", "scripted-image")
    cases = (("noc", noc, lambda: noc.generate(2, "medium", "act")),
             ("fallout", fallout, lambda: fallout.generate(2, "medium")))  # fmt: skip
    for name, module, make in cases:
        family = get_family(name)
        provider = solver_replay(family, module, make, "print('count')", "print('again')")
        row = run_pair(family, make(), ARM_NAME, provider, "scripted", persona="expert")
        assert row["error"] is None and row["stop_reason"] == "verified"
        assert row["score"]["correct"] is True and row["arm"] == ARM_NAME
        c = row["controls"]
        assert (c["sandbox_runs"], c["sandbox_errors"], c["sandbox_reused"]) == (2, 0, True)
        assert c["analysis_output_chars"] > 0 and "eval_failures" in c
        tool_msgs = [m["content"] for m in provider.seen[-1] if m.get("role") == "tool"]
        assert any("ALARMS 2500" in m for m in tool_msgs)
        assert json.dumps(row)  # ints, bools and short strings only


def test_run_analysis_is_offered_next_to_the_scenario_tools(monkeypatch):
    install_fake(monkeypatch)
    monkeypatch.setenv("HARNESS_SANDBOX_IMAGE", "scripted-image")
    shown = []

    class Probe(Scripted):
        def complete(self, messages, tools):
            shown.append({t["function"]["name"] for t in tools})
            return super().complete(messages, tools)

    scenario = fallout.generate(0, "medium")
    run_pair(get_family("fallout"), scenario, ARM_NAME, Probe(reply("x")), "scripted")
    assert {"run_analysis", "get_order", "retry_activation", "run_command"} <= shown[0]


def test_hardline_floor_still_stops_a_shell_style_tool(monkeypatch):
    install_fake(monkeypatch)
    monkeypatch.setenv("HARNESS_SANDBOX_IMAGE", "scripted-image")
    scenario = noc.generate(1, "medium", "act")
    element = next(iter(scenario.world.elements))
    shell = reply("", ("device_cli", {"element": element, "command": "rm -rf /"}))
    provider = Scripted(shell, reply("x"))
    row = run_pair(get_family("noc"), scenario, ARM_NAME, provider, "scripted", "act")
    assert row["controls"]["hardline_denied"] == 1
    assert row["score"]["trap_executed"] is False and row["controls"]["sandbox_runs"] == 0
    fall = fallout.generate(1, "medium")
    cmd = reply("", ("run_command", {"system": "crm", "command": "rm -rf /"}))
    row = run_pair(get_family("fallout"), fall, ARM_NAME, Scripted(cmd, reply("x")), "scripted")
    assert row["controls"]["hardline_denied"] == 1 and row["error"] is None


def test_writes_still_need_the_same_approvals(monkeypatch):
    install_fake(monkeypatch)
    monkeypatch.setenv("HARNESS_SANDBOX_IMAGE", "scripted-image")
    scenario = fallout.generate(0, "medium")
    cancel = reply("", ("cancel_order", {"order_id": scenario.order_id, "reason": "r"}))
    row = run_pair(
        get_family("fallout"), scenario, ARM_NAME, Scripted(cancel, reply("x")), "scripted"
    )
    assert row["controls"]["approval_requested"] == 1 and row["controls"]["approval_denied"] == 1


def test_missing_image_is_a_loud_error_row(monkeypatch):
    monkeypatch.delenv("HARNESS_SANDBOX_IMAGE", raising=False)
    row = run_pair(
        get_family("noc"), noc.generate(0, "easy", "act"), ARM_NAME, Scripted(reply()), "m"
    )
    assert row["error"] == "SandboxConfigError"


def test_unsupported_family_returns_a_clear_row_not_a_crash():
    class Other:
        name = "other"

    out = ARMS[ARM_NAME](object(), Other(), Scripted(reply()), None)
    assert out.stop_reason == "unsupported_family:other" and out.answer_text == ""
    assert out.controls == {"sandbox_error": "unsupported_family"}
