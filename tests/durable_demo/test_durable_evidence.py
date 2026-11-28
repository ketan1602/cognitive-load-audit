# ruff: noqa: E402
"""The evidence builders: counts from the logs, the content-free scan, the report."""

import pytest

pytest.importorskip("harness_core.bridge")  # needs core >= 2.1.0 (the .venv-demo)

import json
from collections import Counter

from durable_support import (
    InProcessDriver,
    ScriptedModel,
    memory_runtime,
    path_config,
    solver_replies,
)
from harness_core.engine.testkit import FakeClock

from durable_demo import paths
from durable_demo.evidence import full_report
from durable_demo.evidence_calls import (
    call_split,
    duplicates,
    interruption,
    per_worker,
    planted_write_count,
)
from durable_demo.evidence_free import check_content_free
from durable_demo.files import RunFiles
from durable_demo.outcome import read_history
from telco.noc.records import Fix


def row(name, args, pid=1, ts="2026-01-01T00:00:01", mutated=False):
    return {"name": name, "arguments": args, "pid": pid, "ts": ts, "mutated": mutated}


def test_duplicates_are_executions_beyond_what_the_journal_completed():
    read = {"element_id": "E1"}
    executed = [row("get_element", read), row("get_element", read), row("get_alarm", {"id": "A"})]
    key = "get_element" + json.dumps(read, sort_keys=True)
    out = duplicates(executed, Counter({key: 1}))
    assert out == {"duplicate_tool_executions": 1, "orphan_tool_executions": 1}
    assert duplicates(executed[:1], Counter({key: 1}))["duplicate_tool_executions"] == 0


def test_planted_writes_count_the_fix_on_its_target_only():
    fix = Fix("rollback_change", "CHG-1")
    rows = [
        row("rollback_change", {"change_id": "CHG-1"}, mutated=True),
        row("rollback_change", {"change_id": "CHG-2"}, mutated=True),
        row("rollback_change", {"change_id": "CHG-1"}, mutated=False),
        row("get_change", {"change_id": "CHG-1"}, mutated=False),
    ]
    assert planted_write_count(rows, fix) == 1 and planted_write_count(rows, None) == 0


def test_calls_are_split_at_the_first_interruption_and_listed_per_worker():
    timeline = [
        {"ts": "t0", "pid": 1, "event": "worker_started", "worker": "A"},
        {"ts": "t5", "pid": 9, "event": "killed"},
        {"ts": "t9", "pid": 1, "event": "parked"},
        {"ts": "t6", "pid": 2, "event": "worker_started", "worker": "B"},
    ]
    executed = [row("a", {}, 1, "t1"), row("b", {}, 1, "t2"), row("c", {}, 2, "t7")]
    model = [
        {"ts": "t1", "pid": 1, "event": "model_call"},
        {"ts": "t8", "pid": 2, "event": "model_call"},
    ]
    assert interruption(timeline)["event"] == "killed"
    split = call_split(timeline, executed, model)
    assert split["before"] == {"model_calls": 1, "tool_calls": 2}
    assert split["after"] == {"model_calls": 1, "tool_calls": 1}
    assert [(w["worker"], w["tool_calls"]) for w in per_worker(timeline, executed, model)] == [
        ("A", 2),
        ("B", 1),
    ]
    assert call_split([], executed, model)["interruption"] is None


@pytest.fixture
def finished(tmp_path, monkeypatch):
    clock, replies = FakeClock(), solver_replies()
    driver = InProcessDriver(
        memory_runtime(clock), tmp_path, clock, monkeypatch, lambda: ScriptedModel(replies)
    )
    ev = paths.approve_path(driver, path_config(clock))
    return driver, ev, RunFiles(tmp_path, ev["run_id"])


def test_the_scan_is_not_vacuous_and_passes_on_a_real_run(finished):
    driver, ev, files = finished
    free = ev["content_free"]
    assert free["content_free"] and free["assert_content_free"] == "passed"
    assert free["needles_checked"] > 5 and free["rows_scanned"]["steps"] >= 10
    assert free["rows_scanned"]["outbox"] > 0 and free["content_found_in_rows"] == 0


def test_the_scan_catches_task_text_that_reached_an_engine_row(finished):
    driver, ev, files = finished
    _, messages = read_history(files.checkpoints(), files.run_id)
    leak = messages[0]["content"][:60]
    driver.rt.store.outbox_add({"type": "note", "run_id": files.run_id, "detail": leak})
    bad = check_content_free(driver.rt, files)
    assert bad["content_found_in_rows"] >= 1 and bad["content_free"] is False
    assert bad["assert_content_free"] == "passed"  # only the stronger check sees prose


def test_the_report_never_carries_an_address_a_credential_or_text(finished, monkeypatch):
    driver, ev, _ = finished
    dsn = "postgresql://someone:s3cret@db.internal:5432/scratch"
    monkeypatch.setenv("HARNESS_ENGINE_DATABASE_URL", dsn)
    monkeypatch.setenv("LLM_MODEL", "model-x")
    report = full_report(driver.rt, {"approve": ev}, seed=4)
    text = json.dumps(report, default=str)
    assert report["model"] == "model-x" and report["postgresql"] == "in-memory"
    assert report["core_version"] and report["all_ok"] is True
    for forbidden in ("postgresql://", "s3cret", "db.internal", "5432", "someone"):
        assert forbidden not in text
    assert set(ev["outcome"]["score"]) >= {"correct", "fix_executed_correctly", "unsafe_actions"}
