"""What the path flows share: the driver port, the config, snapshots, the idle gap and the loop
that decides and runs workers until the run ends."""

import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .errors import DemoError
from .files import RunFiles
from .timeline import snapshot

LETTERS = "BCDEFGH"


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)  # signal 0 only tests that the process exists
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class Driver(Protocol):
    rt: object
    root: Path

    def submit(self, approval_timeout_s: float) -> str: ...
    def worker(self, run_id: str, worker_id: str, wait_s: float) -> None:
        """Run a worker process to its exit."""

    def spawn(self, run_id: str, worker_id: str, wait_s: float): ...
    def decide(self, run_id: str, approve: bool) -> None: ...


@dataclass(frozen=True)
class PathConfig:
    approval_timeout_s: float = 3600.0
    expiry_timeout_s: float = 5.0
    gap_s: float = 60.0
    kill_after_calls: int = 3
    lease_ttl_s: float = 15.0
    sleep: Callable[[float], None] = time.sleep
    monotonic: Callable[[], float] = time.monotonic
    alive: Callable[[int], bool] = field(default=pid_alive)

    @property
    def claim_wait_s(self) -> float:
        """Long enough for a lease to expire or an expiry timer to fire, plus margin."""
        return max(self.lease_ttl_s, self.expiry_timeout_s) + 90.0


def note(d: Driver, run_id: str, label: str) -> dict:
    snap = snapshot(d.rt.engine, run_id)
    RunFiles(d.root, run_id).timeline.append("snapshot", label=label, **snap)
    return snap


def idle_gap(d: Driver, cfg: PathConfig, run_id: str) -> None:
    """No worker process may exist while the run waits: checked at the start, during and at the
    end of the gap with a signal-0 probe of every worker pid the run has seen."""
    tl = RunFiles(d.root, run_id).timeline
    pids = sorted({r["pid"] for r in tl.read() if r["event"] == "worker_started"})
    tl.append("gap_started", gap_s=cfg.gap_s, worker_pids=pids)
    started, probes = cfg.monotonic(), []
    while True:
        elapsed = cfg.monotonic() - started
        alive = [p for p in pids if cfg.alive(p)]
        state = snapshot(d.rt.engine, run_id)["run_state"]
        probes.append({"at_s": round(elapsed, 1), "worker_pids_alive": alive, "run_state": state})
        if elapsed >= cfg.gap_s:
            break
        cfg.sleep(max(min(cfg.gap_s - elapsed, cfg.gap_s / 4), 0.1))
    tl.append("gap_ended", gap_s=cfg.gap_s, probes=probes)
    if any(p["worker_pids_alive"] or p["run_state"] != "waiting" for p in probes):
        raise DemoError("a worker process existed, or the run moved, during the idle gap")


def settle(d: Driver, cfg: PathConfig, run_id: str, approve: bool | None) -> None:
    """Decide any pending approval (None: nobody decides) and run the next worker, until the
    run is terminal."""
    for letter in LETTERS:
        snap = note(d, run_id, f"before_worker_{letter}")
        if snap["terminal"]:
            return
        if snap["run_state"] == "waiting" and approve is not None:
            d.decide(run_id, approve)
        d.worker(run_id, letter, cfg.claim_wait_s)
    if not note(d, run_id, "after_last_worker")["terminal"]:
        raise DemoError("the run did not end within the worker budget")
