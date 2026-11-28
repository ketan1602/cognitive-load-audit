"""The four paths of the demo. Each uses its own run and returns that run's evidence."""

import signal

from .errors import DemoError
from .evidence import path_evidence
from .files import RunFiles
from .paths_base import Driver, PathConfig, idle_gap, note, settle


def _park_first(d: Driver, cfg: PathConfig, timeout_s: float) -> str:
    run_id = d.submit(timeout_s)
    note(d, run_id, "after_submit")
    d.worker(run_id, "A", cfg.claim_wait_s)
    if note(d, run_id, "after_worker_A")["run_state"] != "waiting":
        raise DemoError("worker A did not park at an approval (the run ended or never asked)")
    return run_id


def approve_path(d: Driver, cfg: PathConfig) -> dict:
    run_id = _park_first(d, cfg, cfg.approval_timeout_s)
    idle_gap(d, cfg, run_id)
    settle(d, cfg, run_id, approve=True)
    return path_evidence(d.rt, d.root, run_id, "approve", 1, gap_s=cfg.gap_s)


def deny_path(d: Driver, cfg: PathConfig) -> dict:
    run_id = _park_first(d, cfg, cfg.approval_timeout_s)
    settle(d, cfg, run_id, approve=False)
    return path_evidence(d.rt, d.root, run_id, "deny", 0)


def expiry_path(d: Driver, cfg: PathConfig) -> dict:
    """Nobody decides: a later worker's tick fires the timeout and the run ends expired."""
    run_id = _park_first(d, cfg, cfg.expiry_timeout_s)
    settle(d, cfg, run_id, approve=None)
    return path_evidence(d.rt, d.root, run_id, "expiry", 0, approval_timeout_s=cfg.expiry_timeout_s)


def checkpointed_calls(files: RunFiles) -> int:
    """Tool attempts in the latest checkpoint: calls whose result is safely on disk."""
    store = files.checkpoints()
    ref = store.latest(files.run_id)
    return 0 if ref is None else store.get(ref)["tool_attempts"]


def wait_for_kill_point(d: Driver, cfg: PathConfig, files: RunFiles, proc, timeout_s=300.0) -> int:
    """Poll until `kill_after_calls` calls are checkpointed. The next model call is seconds long,
    so the kill lands while the worker waits for the model, not between a call and its save."""
    deadline = cfg.monotonic() + timeout_s
    while cfg.monotonic() < deadline:
        if proc.poll() is not None:
            raise DemoError("worker A ended before the kill point: lower --kill-after-calls")
        if (done := checkpointed_calls(files)) >= cfg.kill_after_calls:
            return done
        cfg.sleep(0.02)
    raise DemoError("the kill point was not reached in time")


def crash_path(d: Driver, cfg: PathConfig) -> dict:
    run_id = d.submit(cfg.approval_timeout_s)
    note(d, run_id, "after_submit")
    files, proc = RunFiles(d.root, run_id), d.spawn(run_id, "A", cfg.claim_wait_s)
    done = wait_for_kill_point(d, cfg, files, proc)
    proc.send_signal(signal.SIGKILL)
    proc.wait()
    files.timeline.append(
        "killed", worker="A", victim_pid=proc.pid, signal="SIGKILL", checkpointed_tool_calls=done
    )
    note(d, run_id, "after_kill")  # the run is still 'running' on an expiring lease
    settle(d, cfg, run_id, approve=True)  # B recovers and parks; a later worker finishes
    return path_evidence(
        d.rt, d.root, run_id, "crash", 1, kill_after_calls=cfg.kill_after_calls, killed_after=done
    )


PATHS = {"approve": approve_path, "deny": deny_path, "expiry": expiry_path, "crash": crash_path}
