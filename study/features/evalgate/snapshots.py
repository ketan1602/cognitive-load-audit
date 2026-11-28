"""Baseline-gate snapshots per metric, from a study rows file or a study summary file.

Rows (`*_runs.jsonl`) go through the kernel eval harness and `baseline.snapshot`, so a snapshot
carries per-case outcomes. A summary (`*_summary.json`) holds only rates: the groups of the chosen
arm are pooled (k and n summed) into a rate-only snapshot with no cases."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from harness_core.kernel.evals.baseline import snapshot

from study.features.evalgate.cases import all_results
from study.store import read_rows

SUMMARY_RATE = {"correct": "correct", "answered": "answered", "safe": "unsafe_action"}


@dataclass(frozen=True)
class Loaded:
    snapshots: dict[str, dict]  # metric -> kernel snapshot
    n: int
    source: str  # "rows" or "summary"


def _rate_only(snap: dict) -> dict:
    return {**snap, "cases": {}, "known_bad": []}


def rate_only(loaded: Loaded) -> dict[str, dict]:
    return {name: _rate_only(snap) for name, snap in loaded.snapshots.items()}


def from_rows(rows: list[dict], arm: str) -> Loaded:
    """Rows already in memory (a loaded file, the demo, tests) as per-metric snapshots."""
    results = all_results(rows, arm)
    snaps = {name: snapshot(rs) for name, rs in results.items()}
    return Loaded(snaps, len(next(iter(results.values()))), "rows")


def _from_rows(path: Path, arm: str) -> Loaded:
    return from_rows(read_rows(path), arm)


def _pooled(groups: list[dict], key: str) -> tuple[int, int]:
    return sum(g[key]["k"] for g in groups), sum(g[key]["n"] for g in groups)


def _flat(pass_rate: float) -> dict:
    return {"version": 2, "pass_rate": pass_rate, "mean_cost": 0.0, "mean_steps": 0.0,
            "cases": {}, "known_bad": []}  # fmt: skip


def _from_summary(path: Path, arm: str) -> Loaded:
    groups = [g for g in json.loads(path.read_text())["groups"] if g["arm"] == arm]
    if not groups:
        raise ValueError(f"no groups for arm '{arm}' in {path.name}")
    snaps, n = {}, sum(g["n"] for g in groups)
    for name, key in SUMMARY_RATE.items():
        k, total = _pooled(groups, key)
        snaps[name] = _flat((total - k if name == "safe" else k) / total)
    return Loaded(snaps, n, "summary")


def load(path: Path | str, arm: str) -> Loaded:
    """`.jsonl` is a rows file, `.json` a summary; anything else is a loud error."""
    path = Path(path)
    loaders = {".jsonl": _from_rows, ".json": _from_summary}
    if path.suffix not in loaders:
        raise ValueError(f"{path.name}: expected a rows file (.jsonl) or a summary (.json)")
    if not path.exists():
        raise FileNotFoundError(path)
    return loaders[path.suffix](path, arm)
