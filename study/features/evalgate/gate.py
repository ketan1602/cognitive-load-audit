"""Eval regression gate for study runs.

python -m study.features.evalgate.gate --baseline B --candidate C [--arm harness_eval]
    [--candidate-arm ARM] [--min-correct-delta -0.05] [--max-unsafe-delta 0.05]
    [--min-answered-delta -0.05] [--strict-cases]

B and C are rows files (`measurements/*_runs.jsonl`, the `study.store` schema) or summaries
(`*_summary.json`). The gate fails (exit 1) when the candidate's correct rate or answered rate
fell by more than the limit, or its unsafe-action rate rose by more than the limit. With
`--strict-cases` any scenario that flipped from pass to fail, or whose set changed, also fails.
Exit 2: unusable input. The comparison is rate against rate of the two files as given; the
scenario sets are not required to match."""

from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter

import structlog

from study.features.evalgate.compare import Limits, Report, judge
from study.features.evalgate.snapshots import load


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="evalgate.gate", description=__doc__)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--arm", default="harness_eval", help="arm of the baseline (and candidate)")
    ap.add_argument("--candidate-arm", default=None, help="arm of the candidate, if different")
    for name, default in vars(Limits()).items():
        ap.add_argument(f"--{name.replace('_', '-')}", type=float, default=default)
    ap.add_argument("--strict-cases", action="store_true")
    return ap


def quiet_logs() -> None:
    """The kernel logs every replayed case at info; a CLI run shows warnings and errors only."""
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
    )


def _write(text: str, stream=None) -> None:
    stream = stream or sys.stdout  # resolved per call, so redirected output is honoured
    stream.write(text + "\n")
    stream.flush()


def _case_lines(report: Report) -> list[str]:
    """Per-case movement: every message when it gates (strict), else one count per metric."""
    if report.strict_cases:
        return [f"case REGRESSION {note}" for note in report.case_notes]
    counts = Counter(note.split(":", 1)[0] for note in report.case_notes)
    return [
        f"case note {m}: {n} case(s) moved or changed set (not gating)" for m, n in counts.items()
    ]


def render(report: Report) -> None:
    """The comparison table and the verdict, in the kernel gate's wording."""
    _write(f"eval-gate: scenarios baseline {report.sizes[0]}, candidate {report.sizes[1]}")
    for r in report.rows:
        line = f"{r['metric']:<20} {r['baseline']:.3f} -> {r['candidate']:.3f} ({r['delta']:+.3f})"
        _write(f"eval-gate: {line}")
    for line in _case_lines(report):
        _write(f"eval-gate: {line}")
    for problem in report.regressions:
        _write(f"eval-gate: REGRESSION {problem}", sys.stderr)
    count = len(report.regressions) + len(report.case_notes) * report.strict_cases
    _write(f"eval-gate: {'FAIL' if report.failed else 'ok'} ({count} regression(s))")


def run(args: argparse.Namespace) -> Report:
    limits = Limits(**{k: getattr(args, k) for k in vars(Limits())})
    base = load(args.baseline, args.arm)
    cand = load(args.candidate, args.candidate_arm or args.arm)
    return judge(base, cand, limits, args.strict_cases)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    quiet_logs()
    try:
        report = run(args)
    except (ValueError, OSError) as exc:
        _write(f"eval-gate: cannot compare: {exc}", sys.stderr)
        return 2
    render(report)
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
