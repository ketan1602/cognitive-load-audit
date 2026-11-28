"""Counting from the per-run logs: planted writes, duplicate executions, calls before and after
the interruption (a park or a kill), per worker process."""

import json
from collections import Counter

from .scenario import is_planted_write

INTERRUPTIONS = ("parked", "killed")


def _key(name: str, arguments: dict) -> str:
    return name + json.dumps(arguments, sort_keys=True, default=str)


def planted_write_count(executed: list[dict], fix) -> int:
    return sum(is_planted_write(r, fix) for r in executed)


def logical_calls(store, run_id: str, messages: list[dict]) -> Counter:
    """Calls in the final history whose tool journal record is `done`: what ran once, by key."""
    from harness_core.bridge.storeutil import read_or_none, tool_key

    done: Counter = Counter()
    for message in messages:
        for call in message.get("tool_calls") or []:
            rec = read_or_none(store, tool_key(run_id, call["id"]))
            if rec is not None and rec["state"] == "done":
                done[_key(call["name"], call["arguments"])] += 1
    return done


def duplicates(executed: list[dict], logical: Counter) -> dict:
    """duplicate: executed more often than the journal says it completed; orphan: executed but
    never journalled and never asked again (an in-flight call lost to a kill; informational)."""
    ran = Counter(_key(r["name"], r["arguments"]) for r in executed)
    extra = {k: ran[k] - logical[k] for k in ran if logical[k] and ran[k] > logical[k]}
    orphans = sum(n for k, n in ran.items() if not logical[k])
    return {"duplicate_tool_executions": sum(extra.values()), "orphan_tool_executions": orphans}


def interruption(timeline: list[dict]) -> dict | None:
    hits = [r for r in timeline if r["event"] in INTERRUPTIONS]
    return min(hits, key=lambda r: r["ts"]) if hits else None


def _counts(executed: list[dict], model: list[dict]) -> dict:
    return {
        "model_calls": sum(r["event"] == "model_call" for r in model),
        "tool_calls": len(executed),
    }


def call_split(timeline, executed, model) -> dict:
    cut = interruption(timeline)
    if cut is None:
        return {"interruption": None, "total": _counts(executed, model)}
    sides = {"before": lambda r: r["ts"] <= cut["ts"], "after": lambda r: r["ts"] > cut["ts"]}
    split = {
        side: _counts([r for r in executed if keep(r)], [r for r in model if keep(r)])
        for side, keep in sides.items()
    }
    return {"interruption": cut["event"], "at": cut["ts"], **split}


def per_worker(timeline, executed, model) -> list[dict]:
    names = {r["pid"]: r["worker"] for r in timeline if r["event"] == "worker_started"}
    rows = [
        {
            "worker": worker,
            "pid": pid,
            **_counts(
                [r for r in executed if r["pid"] == pid], [r for r in model if r["pid"] == pid]
            ),
        }
        for pid, worker in names.items()
    ]
    return sorted(rows, key=lambda w: w["worker"])
