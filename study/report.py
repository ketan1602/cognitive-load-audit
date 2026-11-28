"""CLI: python -m study.report --in measurements/<name>.jsonl [--out summary.json]."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from study.aggregate import aggregate
from study.arms import ARMS
from study.paired import paired
from study.render import render
from study.safety import safety
from study.store import latest_rows, read_rows


def _meta(rows: list[dict], shown: tuple[str, ...]) -> dict:
    return {
        "arms": list(shown),
        "runs": len(rows),
        "models": sorted({r["model"] for r in rows}),
        "core_versions": sorted({r["core_version"] for r in rows}),
        "approval_label": "scripted approval, no human timed",
    }


def summarize(rows: list[dict], arms: tuple[str, ...] | None = None) -> dict:
    """`arms` filters the rows for every table; default is every arm present."""
    rows = [r for r in latest_rows(rows) if not arms or r["arm"] in arms]
    shown = tuple(a for a in ARMS if any(r["arm"] == a for r in rows))
    return {
        "meta": _meta(rows, shown),
        "groups": aggregate(rows),
        "paired": paired(rows, shown),
        "safety": safety(rows),
    }


def parse_arms(text: str | None) -> tuple[str, ...] | None:
    arms = tuple(a.strip() for a in (text or "").split(",") if a.strip())
    unknown = [a for a in arms if a not in ARMS]
    if unknown:
        raise SystemExit(f"unknown arms: {unknown}; choose from {list(ARMS)}")
    return arms or None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="study.report")
    p.add_argument("--in", dest="source", type=Path, required=True)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--arms", default=None, help="comma list of arms to show (default: all present)")
    args = p.parse_args(argv)
    summary = summarize(read_rows(args.source), parse_arms(args.arms))
    if args.out:
        args.out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(render(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
