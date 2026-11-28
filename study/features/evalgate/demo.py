"""Demo of the eval gate on the recorded measurements (read-only).

python -m study.features.evalgate.demo

Three comparisons per scenario family, all on the junior runs of `measurements/`:
1. harness_eval against itself: must PASS.
2. baseline harness_eval against candidate harness (the arm without the in-loop eval): shows what
   the gate says for that move, on the recorded rows.
3. SYNTHETIC gate-test input: the harness_eval rows with every correct row removed. It is
   built in memory to prove the gate can fail; it is not a result and never leaves this process.
Exit 0 when comparison 1 passed and comparison 3 failed (the gate behaves), else 1."""

from __future__ import annotations

import sys
from pathlib import Path

from study.features.evalgate.compare import Limits, Report, judge
from study.features.evalgate.gate import quiet_logs, render
from study.features.evalgate.snapshots import from_rows
from study.store import read_rows

MEASUREMENTS = Path("measurements")
FILES = {"noc": "noc_junior_runs.jsonl", "fallout": "fallout_junior_runs.jsonl"}
BASE_ARM, OTHER_ARM = "harness_eval", "harness"


def degrade(rows: list[dict], arm: str) -> list[dict]:
    """SYNTHETIC: every row except the correct rows of `arm`."""
    return [r for r in rows if r["arm"] != arm or not (r.get("score") or {}).get("correct")]


def _show(title: str, report: Report) -> None:
    sys.stdout.write(f"\n== {title}\n")
    render(report)


def compare_family(family: str, rows: list[dict]) -> tuple[Report, Report, Report]:
    limits, base = Limits(), from_rows(rows, BASE_ARM)
    same = judge(base, from_rows(rows, BASE_ARM), limits)
    other = judge(base, from_rows(rows, OTHER_ARM), limits)
    synthetic = judge(base, from_rows(degrade(rows, BASE_ARM), BASE_ARM), limits)
    _show(f"{family}: {BASE_ARM} vs itself (expect ok)", same)
    _show(f"{family}: baseline {BASE_ARM} vs candidate {OTHER_ARM}", other)
    _show(f"{family}: SYNTHETIC gate-test input (correct rows dropped), not a result", synthetic)
    return same, other, synthetic


def main() -> int:
    quiet_logs()
    behaves = True
    for family, name in FILES.items():
        same, _other, synthetic = compare_family(family, read_rows(MEASUREMENTS / name))
        behaves = behaves and not same.failed and synthetic.failed
    sys.stdout.write(f"\ndemo: gate behaves as expected: {behaves}\n")
    return 0 if behaves else 1


if __name__ == "__main__":
    raise SystemExit(main())
