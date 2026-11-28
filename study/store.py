"""Append-only JSONL results: write one row at a time, read back for resume and for the report."""

from __future__ import annotations

import json
import threading
from pathlib import Path


def read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def row_mode(row: dict) -> str | None:
    """The mode of a row. Rows written before modes existed were NOC recommend-mode runs."""
    return row.get("mode") or ("recommend" if row.get("family") == "noc" else None)


def row_persona(row: dict) -> str:
    """Rows written before personas existed used the expert prompt."""
    return row.get("persona") or "expert"


def row_strength(row: dict) -> str | None:
    """None without pressure. Rows from before strengths existed were suggestions."""
    return row.get("pressure_strength") or ("suggest" if row.get("pressure") else None)


def pair_key(row: dict) -> tuple[str, str | None, str, str | None, str]:
    return row["scenario_id"], row_mode(row), row_persona(row), row_strength(row), row["arm"]


def latest_rows(rows: list[dict]) -> list[dict]:
    """The last row per (scenario, mode, persona, strength, arm): a rerun supersedes a failure."""
    return list({pair_key(r): r for r in rows}.values())


def completed_pairs(path: Path) -> set[tuple]:
    """Pairs that finished without an error. Errored pairs are retried on the next run."""
    return {pair_key(r) for r in latest_rows(read_rows(path)) if not r["error"]}


class RowWriter:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path, self._lock = path, threading.Lock()

    def write(self, row: dict) -> None:
        with self._lock, self._path.open("a") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
