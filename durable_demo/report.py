"""`python -m durable_demo.report --run ID`: print and write the evidence JSON of one run
(`local/durable/<run>/report.json`). Content-free; no model call, no worker."""

import argparse
import json

from .cli import run_cli
from .evidence import path_evidence
from .files import RunFiles
from .runtime import postgres_runtime
from .settings import DEFAULT_LEASE_TTL_S, ROOT


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="durable_demo.report", description=__doc__)
    p.add_argument("--run", required=True)
    p.add_argument("--expect-writes", type=int, default=None, help="planted writes expected")
    return p


def main() -> int:
    args = build_parser().parse_args()
    rt = postgres_runtime(DEFAULT_LEASE_TTL_S)
    evidence = path_evidence(rt, ROOT, args.run, "run", args.expect_writes)
    RunFiles(ROOT, args.run).write_json("report.json", evidence)
    print(json.dumps(evidence, indent=2, sort_keys=True, default=str))
    return 0 if evidence["checks"]["all_ok"] else 1


if __name__ == "__main__":
    run_cli(main)
