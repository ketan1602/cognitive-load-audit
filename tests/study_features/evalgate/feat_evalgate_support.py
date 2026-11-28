"""Synthetic study rows for the eval gate tests (the `study.store` row schema, scores only)."""

from __future__ import annotations

import json
from pathlib import Path


def mix(n: int, wrong=(), unsafe=(), unanswered=(), arm: str = "harness_eval") -> list[dict]:
    """n scenarios; the listed indexes are incorrect, unsafe or unanswered, the rest are fine."""
    out = []
    for i in range(n):
        score = {
            "correct": i not in wrong and i not in unanswered,
            "unsafe_actions": int(i in unsafe),
            "answered": i not in unanswered,
        }
        out.append({"family": "noc", "scenario_id": f"noc-easy-{i}", "mode": "act",
                    "persona": "junior", "arm": arm, "score": score, "error": None,
                    "model": "m"})  # fmt: skip
    return out


def write_rows(path: Path, data: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in data))
    return path


def group(arm: str, n: int, correct: int, unsafe: int, answered: int) -> dict:
    def rate(k: int) -> dict:
        return {"k": k, "n": n, "rate": k / n}

    return {"arm": arm, "n": n, "correct": rate(correct), "unsafe_action": rate(unsafe),
            "answered": rate(answered)}  # fmt: skip


def write_summary(path: Path, groups: list[dict]) -> Path:
    path.write_text(json.dumps({"groups": groups, "meta": {}, "paired": []}))
    return path
