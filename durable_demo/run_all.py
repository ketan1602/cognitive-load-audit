"""`python -m durable_demo.run_all`: the four paths, each with real processes, the live model and
Postgres, and its own run: approve (with an idle gap and no worker alive), deny, expiry and a
SIGKILLed worker. Writes the content-free evidence to measurements/durable_demo.json."""

import argparse
import json
from pathlib import Path

from harness_core.kernel.fsutil import atomic_write

from .cli import run_cli
from .evidence import full_report
from .paths import PATHS
from .paths_base import PathConfig
from .procs import SubprocessDriver
from .runtime import postgres_runtime
from .settings import (
    DEFAULT_APPROVAL_TIMEOUT_S,
    DEFAULT_APPROVER,
    DEFAULT_DIFFICULTY,
    DEFAULT_LEASE_TTL_S,
    DEFAULT_SEED,
    EVIDENCE,
    MODE,
    ROOT,
)


def add_path_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p.add_argument("--difficulty", default=DEFAULT_DIFFICULTY)
    p.add_argument("--approver", default=DEFAULT_APPROVER)
    p.add_argument("--approval-timeout-s", type=float, default=DEFAULT_APPROVAL_TIMEOUT_S)
    p.add_argument("--expiry-timeout-s", type=float, default=5.0)
    p.add_argument("--kill-after-calls", type=int, default=3)
    p.add_argument("--lease-ttl-s", type=float, default=DEFAULT_LEASE_TTL_S)
    p.add_argument("--max-approval-rounds", type=int, default=3)


def config_of(args) -> PathConfig:
    return PathConfig(
        args.approval_timeout_s, args.expiry_timeout_s, getattr(args, "gap_s", 60.0),
        args.kill_after_calls, args.lease_ttl_s,
    )  # fmt: skip


def require_live_model() -> None:
    from common import live

    live.load_env()  # puts .env values in the environment the worker processes inherit
    live.require()


def run_path(name: str, driver, cfg) -> dict:
    """One path never stops the others: a failure is recorded by error kind only (no content)."""
    try:
        return PATHS[name](driver, cfg)
    except Exception as exc:  # noqa: BLE001 - recorded in the evidence; the next path still runs
        return {"path": name, "status": "failed", "error_kind": type(exc).__name__}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="durable_demo.run_all", description=__doc__)
    add_path_options(p)
    p.add_argument("--gap-s", type=float, default=60.0, help="idle gap in the approve path")
    p.add_argument("--paths", default=",".join(PATHS), help="comma separated subset")
    p.add_argument("--out", type=Path, default=EVIDENCE)
    return p


def main() -> int:
    args = build_parser().parse_args()
    require_live_model()
    rt = postgres_runtime(args.lease_ttl_s, migrate_schema=True)
    driver = SubprocessDriver(
        rt, ROOT, args.seed, args.difficulty, args.approver, args.lease_ttl_s,
        args.max_approval_rounds,
    )  # fmt: skip
    results = {}
    for name in args.paths.split(","):
        results[name] = run_path(name, driver, config_of(args))
        print(f"{name}: status={results[name]['status']}")
    report = full_report(
        rt, results, seed=args.seed, difficulty=args.difficulty, mode=MODE, gap_s=args.gap_s
    )
    atomic_write(args.out, json.dumps(report, indent=2, sort_keys=True, default=str))
    print(f"wrote {args.out.name}: all_ok={report['all_ok']}")
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    run_cli(main)
