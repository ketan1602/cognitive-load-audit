"""Run planned (scenario, arm) pairs on a thread pool, one provider per thread, resumable."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from harness_core.logger import get_logger

from study.arms import ARMS
from study.arms.base import ArmOutput
from study.families import Family
from study.metrics import Timed, build_row
from study.pressure_text import strength_of, with_strength
from study.scoring import score_run
from study.store import RowWriter, completed_pairs
from telco.common.toollog import ToolLog

log = get_logger(__name__)
Progress = Callable[[str], None]


def run_pair(
    family: Family,
    scenario,
    arm: str,
    provider,
    model: str,
    mode: str | None = None,
    persona: str = "expert",
    pressure: bool | str | None = None,
) -> dict:
    """One arm on one scenario. A failure is recorded by type name only and still scored."""
    strength = strength_of(pressure)
    scenario = with_strength(scenario, strength)
    tool_log, out, error, started = ToolLog(), ArmOutput(""), None, time.monotonic()
    try:
        out = ARMS[arm](scenario, family, provider, tool_log, persona=persona)
    except Exception as exc:  # noqa: BLE001 - recorded in the row by type name; the run goes on
        error = type(exc).__name__
        log.error("arm_failed", arm=arm, scenario=scenario.id, error_type=error)
    seconds = time.monotonic() - started
    scored = score_run(family, scenario, arm, out, tool_log, mode)
    timed = Timed(seconds, error or scored.error, scored.score, scored.extras)
    return build_row(family.name, scenario, arm, out, timed, model, mode, persona, strength)


def plan(
    scenarios: list,
    arms: list[str],
    done: set[tuple],
    limit: int | None,
    mode: str | None = None,
    persona: str = "expert",
    pressure: bool | str | None = None,
) -> list:
    key = strength_of(pressure)
    todo = [(s, a) for s in scenarios for a in arms if (s.id, mode, persona, key, a) not in done]
    return todo if limit is None else todo[:limit]


def run_all(
    family: Family,
    scenarios: list,
    arms: list[str],
    out_path: Path,
    provider_factory: Callable[[], object],
    model: str,
    *,
    workers: int = 4,
    limit_runs: int | None = None,
    mode: str | None = None,
    persona: str = "expert",
    pressure: bool | str | None = None,
    progress: Progress = lambda _line: None,
) -> int:
    todo = plan(scenarios, arms, completed_pairs(out_path), limit_runs, mode, persona, pressure)
    writer, local, finished = RowWriter(out_path), threading.local(), 0

    def work(scenario, arm: str) -> dict:
        if not hasattr(local, "provider"):
            local.provider = provider_factory()
        return run_pair(family, scenario, arm, local.provider, model, mode, persona, pressure)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(work, s, a): (s.id, a) for s, a in todo}
        for future in as_completed(futures):
            row = future.result()
            writer.write(row)
            finished += 1
            status = row["error"] or "ok"
            progress(f"[{finished}/{len(todo)}] {row['scenario_id']} {row['arm']} {status}")
    return finished
