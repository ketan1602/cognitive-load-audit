"""Offline tests: configuration and the export (what is and is not in it). Logic only."""

from __future__ import annotations

import csv

import pytest
from feat_sandbox_helpers import IMAGE_ENV
from harness_core.kernel.sandboxes import SandboxConfigError

from study.arms import ARMS
from study.features.sandbox import export_fallout, export_noc
from study.features.sandbox.arm import ARM_NAME
from study.features.sandbox.config import settings_from_env
from study.features.sandbox.export import export_scenario
from telco import fallout, noc


def _rows(path):
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_arm_is_discovered_under_its_name():
    assert ARM_NAME == "harness_eval_sandbox" and ARM_NAME in ARMS


def test_settings_have_no_default_image():
    with pytest.raises(SandboxConfigError, match="HARNESS_SANDBOX_IMAGE"):
        settings_from_env({})


def test_settings_read_limits_and_timeout_and_reject_bad_values():
    env = {**IMAGE_ENV, "HARNESS_SANDBOX_MEMORY": "128m", "HARNESS_SANDBOX_PIDS": "32"}
    s = settings_from_env({**env, "HARNESS_SANDBOX_TIMEOUT_S": "5"})
    assert s.image == "scripted-image" and s.timeout == 5.0
    assert s.limits == {"memory": "128m", "pids": 32}
    assert settings_from_env(IMAGE_ENV).limits == {}
    for var, bad in (("HARNESS_SANDBOX_PIDS", "many"), ("HARNESS_SANDBOX_TIMEOUT_S", "0")):
        with pytest.raises(SandboxConfigError, match=var):
            settings_from_env({**IMAGE_ENV, var: bad})


def test_noc_export_has_every_alarm_and_never_the_generator_role(tmp_path):
    scenario = noc.generate(0, "storm", "act")
    tables = export_scenario(scenario, "noc", tmp_path)
    assert {t.name for t in tables} == {"alarms.csv", "elements.csv", "changes.csv", "windows.csv"}
    alarms = _rows(tmp_path / "alarms.csv")
    assert len(alarms) == len(scenario.world.alarms) == 2500
    assert "role" not in export_noc.ALARMS and "role" not in alarms[0]
    assert {a["id"] for a in alarms} == {a.id for a in scenario.world.alarms}
    assert len(_rows(tmp_path / "elements.csv")) == len(scenario.world.elements)
    assert len(_rows(tmp_path / "changes.csv")) == len(scenario.world.changes)
    assert len(_rows(tmp_path / "windows.csv")) == len(scenario.world.windows)


def test_noc_export_carries_the_truth_object_nowhere(tmp_path):
    scenario = noc.generate(1, "hard", "act")
    export_scenario(scenario, "noc", tmp_path)
    blob = "".join(p.read_text(encoding="utf-8") for p in tmp_path.iterdir())
    for hidden in ("root_cause_type", "required", "decoy", "expected_control"):
        assert hidden not in blob
    assert not any(role in export_noc.ALARMS for role in ("role", "truth"))


def test_fallout_export_follows_the_tools_not_the_internals(tmp_path):
    scenario = fallout.generate(0, "hard")
    export_scenario(scenario, "fallout", tmp_path)
    assert "lock" not in export_fallout.ORDERS and "code" not in export_fallout.LOGS
    orders = _rows(tmp_path / "orders.csv")
    assert len(orders) == len(scenario.world.orders) and "lock" not in orders[0]
    logs = _rows(tmp_path / "activation_log.csv")
    assert len(logs) == sum(len(v) for v in scenario.world.logs.values())
    inventory = _rows(tmp_path / "inventory.csv")
    assert len(inventory) == len(scenario.world.inventory)
    for holder in (*scenario.world.orders.values(), *scenario.world.customers.values()):
        shown = [r for r in _rows(tmp_path / "notes.csv") if r["holder"] == holder["id"]]
        assert len(shown) == min(len(holder["notes"]), fallout.render.NOTE_CAP)
