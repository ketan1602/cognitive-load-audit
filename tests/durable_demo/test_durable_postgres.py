# ruff: noqa: E402
"""The approve path on a real Postgres (scripted model, in-process workers). Skipped unless
HARNESS_ENGINE_TEST_DSN is set; the DSN is only handed to the store through the environment and is
never printed. The owner runs the real demo (live model, separate processes) with run_all."""

import os
import time

import pytest

pytest.importorskip("harness_core.bridge")  # needs core >= 2.1.0 (the .venv-demo)

from durable_support import InProcessDriver, ScriptedModel, path_config, solver_replies
from harness_core.engine.testkit import FakeClock

from durable_demo import paths
from durable_demo.runtime import postgres_runtime


def test_approve_path_on_postgres(tmp_path, monkeypatch):
    dsn = os.environ.get("HARNESS_ENGINE_TEST_DSN")
    if not dsn:
        pytest.skip("HARNESS_ENGINE_TEST_DSN not set: no Postgres server was provided")
    monkeypatch.setenv("HARNESS_ENGINE_DATABASE_URL", dsn)
    rt = postgres_runtime(15.0, migrate_schema=True)
    if rt.engine.list_runs(state="queued"):
        pytest.skip("other runs are queued in this database; a worker would claim them")
    replies = solver_replies()
    clock = FakeClock()  # only the orchestration's sleeps; the engine uses the database clock
    driver = InProcessDriver(rt, tmp_path, clock, monkeypatch, lambda: ScriptedModel(replies))
    cfg = path_config(clock, gap_s=0.0, sleep=lambda s: time.sleep(min(s, 0.2)))
    ev = paths.approve_path(driver, cfg)
    assert ev["checks"]["all_ok"], ev["checks"]
    assert ev["final"]["run_state"] == "succeeded" and ev["epochs_observed"] == [1, 2]
    assert "PostgreSQL" in rt.server_version()
