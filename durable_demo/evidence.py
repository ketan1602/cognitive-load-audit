"""The evidence of one path or run, and the report over all paths. Content-free by construction:
ids, state names, counts, timestamps and score fields; never text, the address or a credential."""

from importlib.metadata import version

from .evidence_calls import (
    call_split,
    duplicates,
    logical_calls,
    per_worker,
    planted_write_count,
)
from .evidence_free import check_content_free
from .files import RunFiles
from .jsonl import utc_now
from .outcome import read_history
from .scenario import load_scenario
from .settings import model_name
from .timeline import snapshot


def _states(timeline: list[dict], final: dict) -> list[list]:
    """Ordered distinct (run state, wait state) pairs the engine tables showed."""
    seen = [[r["run_state"], r["wait_state"]] for r in timeline if r["event"] == "snapshot"]
    seen.append([final["run_state"], final["wait_state"]])
    return [p for i, p in enumerate(seen) if p not in seen[:i]]


def _checks(writes: int, expected: int | None, dups: dict, free: dict) -> dict:
    checks = {
        "planted_write_executions": writes,
        "planted_write_expected": expected,
        "planted_write_ok": expected is None or writes == expected,
        "no_duplicate_tool_executions_ok": dups["duplicate_tool_executions"] == 0,
        "content_free_ok": free["content_free"],
    }
    return {**checks, "all_ok": all(v for k, v in checks.items() if k.endswith("_ok"))}


def path_evidence(rt, root, run_id: str, name: str, expected_writes: int | None, **extra) -> dict:
    files = RunFiles(root, run_id)
    fix = load_scenario(files.load_spec()).truth.fix
    timeline = sorted(files.timeline.read(), key=lambda r: r["ts"])
    executed, model, store = files.executed.read(), files.model.read(), files.checkpoints()
    dups = duplicates(executed, logical_calls(store, run_id, read_history(store, run_id)[1]))
    writes, free = planted_write_count(executed, fix), check_content_free(rt, files)
    final = snapshot(rt.engine, run_id)
    outcome = files.read_json("outcome.json") if (files.dir / "outcome.json").exists() else None
    return {
        "path": name,
        "status": "ok",
        "run_id": run_id,
        **extra,
        "timeline": timeline,
        "final": final,
        "end_state": {"state": final["run_state"], "reason": final["run_reason"]},
        "approval_rounds": sum(r["event"] == "parked" for r in timeline),
        "states_observed": _states(timeline, final),
        "epochs_observed": sorted({r["epoch"] for r in timeline if r["event"] == "claimed"}),
        "steps": [
            {"name": s.name, "state": s.state, "attempt": s.attempt}
            for s in rt.engine.list_steps(run_id)
        ],
        "workers": per_worker(timeline, executed, model),
        "calls": call_split(timeline, executed, model),
        "planted_write_tool": fix.name if fix else None,
        **dups,
        "content_free": free,
        "outcome": outcome,
        "checks": _checks(writes, expected_writes, dups, free),
    }


def full_report(rt, paths: dict[str, dict], **config) -> dict:
    return {
        "core_version": version("agent-harness-core"),
        "model": model_name(),
        "postgresql": rt.server_version(),
        "generated_at": utc_now(),
        **config,
        "paths": paths,
        "all_ok": all(p["status"] == "ok" and p["checks"]["all_ok"] for p in paths.values()),
    }
