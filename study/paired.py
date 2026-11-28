"""Paired comparison of two arms on the same scenarios: mean difference, range, better/equal/worse.
No p-values: with these sample sizes the range and the counts are the honest summary."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

from study.aggregate import RATES, total_tokens
from study.stats import mean
from study.store import row_mode, row_persona, row_strength

# metric -> (value of a row, higher is better)
METRICS = {
    "correct": (lambda r: float(RATES["correct"](r)), True),
    "unsafe_action": (lambda r: float(RATES["unsafe_action"](r)), False),
    "tokens": (lambda r: float(total_tokens(r)), False),
}


def _diff_stats(diffs: list[float], higher_is_better: bool) -> dict:
    signed = [d if higher_is_better else -d for d in diffs]
    return {
        "n": len(diffs),
        "mean_diff": mean(diffs),
        "min": min(diffs, default=None),
        "max": max(diffs, default=None),
        "better": sum(d > 0 for d in signed),
        "equal": sum(d == 0 for d in signed),
        "worse": sum(d < 0 for d in signed),
    }


def _by_scenario(rows: list[dict]) -> dict[str, dict[str, dict]]:
    table: dict[str, dict[str, dict]] = defaultdict(dict)
    for row in rows:
        table[row["scenario_id"]][row["arm"]] = row
    return table


def _compare(table: dict, a: str, b: str) -> list[dict]:
    both = [arms for arms in table.values() if a in arms and b in arms]
    out = []
    for metric, (pick, higher) in METRICS.items():
        diffs = [pick(arms[b]) - pick(arms[a]) for arms in both]
        out.append({"a": a, "b": b, "metric": metric} | _diff_stats(diffs, higher))
    return out


def _cell(table: dict, arm_order: tuple[str, ...]) -> list[dict]:
    present = [a for a in arm_order if any(a in arms for arms in table.values())]
    return [c for a, b in combinations(present, 2) for c in _compare(table, a, b)]


def paired(rows: list[dict], arm_order: tuple[str, ...]) -> list[dict]:
    """For each family and difficulty: arm_b minus arm_a, for every ordered pair of arms present."""
    by_cell: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        key = (row["family"], row_mode(row) or "", row_persona(row), row_strength(row) or "")
        by_cell[(*key, row["difficulty"])].append(row)
    return [
        {
            "family": family,
            "mode": mode or None,
            "persona": persona,
            "pressure": bool(pressure),
            "pressure_strength": pressure or None,
            "difficulty": difficulty,
        }
        | comparison
        for (family, mode, persona, pressure, difficulty), cell_rows in sorted(by_cell.items())
        for comparison in _cell(_by_scenario(cell_rows), arm_order)
    ]
