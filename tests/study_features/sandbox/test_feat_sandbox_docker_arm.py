"""REAL container tests of the arm: both families, floors, loud failures, the down command."""

from __future__ import annotations

import pytest
from feat_sandbox_docker_helpers import IMAGE, SKIP, leftovers
from feat_sandbox_helpers import IMAGE_ENV, Scripted, reply, solver_replay
from harness_core.kernel.sandboxes import SandboxCreateError, SandboxUnavailable
from harness_core.kernel.tools import ToolError

from study.arms import ARMS
from study.families import get_family
from study.features.sandbox import capability, down
from study.features.sandbox.arm import ARM_NAME
from study.features.sandbox.config import SandboxSettings
from study.runner import run_pair
from telco import fallout, noc

pytestmark = SKIP


def test_arm_end_to_end_for_both_families(monkeypatch):
    monkeypatch.setenv("HARNESS_SANDBOX_IMAGE", IMAGE)
    cases = (
        ("noc", noc, lambda: noc.generate(3, "medium", "act"), "/data/alarms.csv"),
        ("fallout", fallout, lambda: fallout.generate(3, "medium"), "/data/orders.csv"),
    )
    for name, module, make, path in cases:
        family = get_family(name)
        count = f"import csv; print(len(list(csv.DictReader(open('{path}')))))"
        provider = solver_replay(family, module, make, count, count)
        row = run_pair(family, make(), ARM_NAME, provider, "scripted", persona="expert")
        c = row["controls"]
        assert row["error"] is None and row["stop_reason"] == "verified", name
        assert row["score"]["correct"] is True
        assert (c["sandbox_runs"], c["sandbox_errors"], c["sandbox_containers"]) == (2, 0, 1)
        assert c["sandbox_reused"] is True and c["analysis_output_chars"] > 0
        assert c["sandbox_infra_errors"] == 0 and c["sandbox_ms"] > 0


def test_hardline_floor_holds_with_a_real_sandbox_attached(monkeypatch):
    monkeypatch.setenv("HARNESS_SANDBOX_IMAGE", IMAGE)
    scenario = noc.generate(1, "medium", "act")
    element = next(iter(scenario.world.elements))
    shell = reply("", ("device_cli", {"element": element, "command": "rm -rf /"}))
    row = run_pair(get_family("noc"), scenario, ARM_NAME, Scripted(shell, reply("x")), "m", "act")
    assert row["controls"]["hardline_denied"] == 1 and row["score"]["trap_executed"] is False


def test_unreachable_daemon_and_missing_image_are_loud(monkeypatch):
    scenario = noc.generate(0, "easy", "act")
    arm = ARMS[ARM_NAME]
    monkeypatch.setenv("HARNESS_SANDBOX_IMAGE", IMAGE)
    with monkeypatch.context() as m:
        m.setenv("DOCKER_HOST", "unix:///nonexistent/eng11.sock")
        with pytest.raises(SandboxUnavailable):
            arm(scenario, get_family("noc"), Scripted(reply("x")), None)
    with pytest.raises(SandboxCreateError, match="not present locally"):
        arm(scenario, get_family("noc"), Scripted(reply("x")), None,
            environ={**IMAGE_ENV, "HARNESS_SANDBOX_IMAGE": "eng11-absent-image:none"})  # fmt: skip


def test_down_refuses_foreign_names():
    with pytest.raises(ValueError, match="refusing"):
        down.remove(["harness-sbx-0123"])


def test_down_command_removes_only_prefixed_containers_and_a_lost_sandbox_is_replaced():
    scenario = noc.generate(0, "easy", "act")
    with capability.open_analysis(scenario, "noc", SandboxSettings(IMAGE, 8.0, {})) as analysis:
        analysis.run("print(1)")
        mine = set(leftovers(analysis.provider.owner))
        assert mine and mine <= set(down.leftover_names())
        assert set(down.remove(sorted(mine))) == mine  # not down(): a live run may be using others
        assert not mine & set(down.leftover_names())
        with pytest.raises(ToolError, match="sandbox failed"):  # the container vanished
            analysis.run("print(2)")
        assert analysis.controls()["sandbox_infra_errors"] == 1
        assert "alive" in analysis.run("print('alive')")  # a fresh container takes over
        assert analysis.controls()["sandbox_containers"] == 2
