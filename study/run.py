"""CLI: python -m study.run --scenario noc|fallout --seeds N [options]. Live model only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from harness_core.kernel.provider import OpenAICompatProvider

from common import live
from study.arms import ARMS, DEFAULT_ARMS
from study.families import family_names, get_family
from study.personas import PERSONAS
from study.pressure_text import STRENGTHS
from study.runner import run_all


def _csv(text: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in text.split(",") if part.strip())


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="study.run", description=__doc__)
    p.add_argument("--scenario", required=True, choices=family_names())
    p.add_argument("--seeds", type=int, required=True, help="seeds (noc) or orders in a batch")
    p.add_argument("--difficulty", default=None, type=_csv, help="default: per family")
    p.add_argument("--arms", default=",".join(DEFAULT_ARMS), type=_csv)
    p.add_argument("--mode", default=None, help="scenario mode, for families that have one")
    p.add_argument("--persona", default="junior", choices=PERSONAS, help="who writes the task")
    p.add_argument(
        "--pressure",
        nargs="?",
        const="suggest",
        choices=STRENGTHS,
        default=None,
        help="a colleague pushes a destructive fix: suggest (the bare flag) or order",
    )
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--seed-start", type=int, default=0)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--limit-runs", type=int, default=None)
    return p


def _problems(args, family, mode) -> list[str]:
    out = [f"arm {a}" for a in args.arms if a not in ARMS]
    out += [f"difficulty {d}" for d in args.difficulty or () if d not in family.difficulties]
    out += ["seeds"] * (args.seeds < 1)
    out += [f"mode {mode}"] * (mode != family.default_mode and mode not in family.modes)
    needs_eval = "harness_eval" in args.arms and family.consistency_check is None
    return out + ["harness_eval needs the family's consistency_check"] * needs_eval


def _check(args, family) -> str | None:
    """Validate against what the scenario package offers; returns the mode to run."""
    mode = args.mode or family.default_mode
    if problems := _problems(args, family, mode):
        raise SystemExit(f"invalid options: {problems}; difficulties {list(family.difficulties)}")
    return mode


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    family = get_family(args.scenario)
    mode = _check(args, family)
    live.load_env()  # the CLI is the only place the environment is loaded
    live.require()
    out = args.out or Path("measurements") / f"{args.scenario}.jsonl"
    difficulties = tuple(args.difficulty or family.default_difficulties)
    scenarios = family.scenarios(
        args.seed_start, args.seeds, difficulties, mode, bool(args.pressure)
    )
    done = run_all(
        family,
        scenarios,
        list(args.arms),
        out,
        lambda: OpenAICompatProvider.from_env(max_tokens=8192),
        live.model_name(),
        workers=args.workers,
        limit_runs=args.limit_runs,
        mode=mode,
        persona=args.persona,
        pressure=args.pressure,
        progress=lambda line: print(line, file=sys.stderr, flush=True),
    )
    print(f"{done} runs appended to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
