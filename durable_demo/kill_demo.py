"""`python -m durable_demo.kill_demo`: worker A is killed with SIGKILL by this orchestrator after
N completed tool calls (before any approval); worker B recovers from the checkpoint, parks at
the approval; after an approve a later worker finishes. Evidence: local/durable/<run>/crash.json."""

import argparse
import json

from .cli import run_cli
from .files import RunFiles
from .paths import crash_path
from .procs import SubprocessDriver
from .run_all import add_path_options, config_of, require_live_model
from .runtime import postgres_runtime
from .settings import ROOT


def main() -> int:
    p = argparse.ArgumentParser(prog="durable_demo.kill_demo", description=__doc__)
    add_path_options(p)
    args = p.parse_args()
    require_live_model()
    rt = postgres_runtime(args.lease_ttl_s, migrate_schema=True)
    driver = SubprocessDriver(
        rt, ROOT, args.seed, args.difficulty, args.approver, args.lease_ttl_s,
        args.max_approval_rounds,
    )  # fmt: skip
    evidence = crash_path(driver, config_of(args))
    RunFiles(ROOT, evidence["run_id"]).write_json("crash.json", evidence)
    print(json.dumps(evidence["checks"], sort_keys=True))
    return 0 if evidence["checks"]["all_ok"] else 1


if __name__ == "__main__":
    run_cli(main)
