"""One worker process's job: claim the run, run a segment (to a park or to the end), exit.

The claim is global in the engine (it takes the next queued run), so the worker first refuses to
start when any other run is queued: it must never take, or fail, a run that is not its own."""

import time
from collections.abc import Callable
from pathlib import Path

from harness_core.bridge import (
    BridgeActivity,
    BridgeConfig,
    DirectoryPayloads,
    register_agent_activity,
)
from harness_core.engine import states
from harness_core.engine.worker import ActivityRegistry, Worker
from harness_core.kernel.loop import Limits
from harness_core.kernel.trace import InMemoryTelemetry

from .capabilities import ProviderFactory, capability_factory
from .errors import DemoError
from .files import RunFiles
from .outcome import compute_outcome
from .runtime import Runtime
from .settings import WORKFLOW
from .timeline import TimelineActivity

LIMITS = Limits(max_steps=30, max_cost=5.0, max_wall_seconds=900.0, max_tokens=1_000_000)


def refuse_foreign_queued(rt: Runtime, run_id: str) -> None:
    others = [r for r in rt.engine.list_runs(state=states.QUEUED) if r.run_id != run_id]
    if others:
        raise DemoError(f"{len(others)} other run(s) are queued; a worker would claim them")


def make_activity(
    rt: Runtime, files: RunFiles, provider_factory, worker_id: str, max_approval_rounds: int = 3
):
    """The bridge activity for this run behind the timeline wrapper, and its checkpoint store."""
    spec = files.load_spec()
    payloads = DirectoryPayloads(files.dir, capability_factory(files, provider_factory))
    config = BridgeConfig(
        InMemoryTelemetry(),
        spec.approval_timeout_s,
        LIMITS,
        rt.metrics,
        max_approval_rounds=max_approval_rounds,
    )
    store = payloads.checkpoints(files.run_id)
    bridge = BridgeActivity(rt.engine, payloads, config)
    return TimelineActivity(bridge, files, store, worker_id), store


def _worker(
    rt: Runtime, files: RunFiles, provider_factory, worker_id: str, ttl: float, rounds: int
):
    activity, store = make_activity(rt, files, provider_factory, worker_id, rounds)
    registry = ActivityRegistry()
    register_agent_activity(registry, WORKFLOW, activity)
    return Worker(rt.engine, registry, worker_id, ttl, metrics=rt.metrics), store


def _counters(rt: Runtime) -> dict:
    return {
        n + "".join(f",{k}={v}" for k, v in labels): int(value)
        for (n, labels), value in sorted(rt.metrics.counters.items())
        if n.startswith(("bridge_", "worker_", "waits_"))
    }


def _record_end(rt: Runtime, files: RunFiles, store, worker_id: str, outcome: str) -> dict:
    run, tl = rt.engine.get_run(files.run_id), files.timeline
    if run.state == states.WAITING:
        wait = rt.engine.get_wait(files.run_id)
        tl.append("parked", worker=worker_id, epoch=run.epoch, request_id=wait.request_id)
    elif states.is_terminal(run.state):
        files.write_json("outcome.json", compute_outcome(files, store, run))
        tl.append("finished", worker=worker_id, epoch=run.epoch, state=run.state, reason=run.reason)
    tl.append("worker_exit", worker=worker_id, outcome=outcome, run_state=run.state)
    return {"worker": worker_id, "outcome": outcome, "run_state": run.state, "epoch": run.epoch}


def run_worker(
    rt: Runtime,
    root: Path,
    run_id: str,
    worker_id: str,
    provider_factory: ProviderFactory,
    lease_ttl_s: float,
    wait_s: float,
    poll_s: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
    max_approval_rounds: int = 3,
) -> dict:
    files = RunFiles(root, run_id)
    refuse_foreign_queued(rt, run_id)
    worker, store = _worker(
        rt, files, provider_factory, worker_id, lease_ttl_s, max_approval_rounds
    )
    files.timeline.append("worker_started", worker=worker_id)
    deadline = monotonic() + wait_s
    while (outcome := _tick_and_claim(rt, worker)) is None:
        if monotonic() >= deadline:
            raise DemoError(f"nothing to claim for the run within {wait_s:g}s")
        sleep(poll_s)
    result = _record_end(rt, files, store, worker_id, outcome)
    files.timeline.append("counters", worker=worker_id, counters=_counters(rt))
    return result


def _tick_and_claim(rt: Runtime, worker: Worker) -> str | None:
    rt.engine.tick()  # releases a decided wait, fires a timeout, reclaims an expired lease
    return worker.run_once()
