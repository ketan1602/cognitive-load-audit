"""`python -m durable_demo.decide --run ID --approve|--deny --as APPROVER`: a different process
writes the decision through the approvals port the engine polls, then ticks the engine so the
wait is settled. Records the approver id and the time. Needs no model and starts no worker."""

import argparse
import json

from harness_core.engine import states

from .cli import run_cli
from .errors import DemoError
from .files import RunFiles
from .runtime import Runtime, postgres_runtime
from .settings import DEFAULT_LEASE_TTL_S, ROOT
from .timeline import snapshot

DECISIONS = {True: "approved", False: "denied"}


def decide(rt: Runtime, root, run_id: str, approve: bool, approver: str) -> dict:
    wait = rt.engine.get_wait(run_id)
    run = rt.engine.get_run(run_id)
    if run.state != states.WAITING or wait is None or wait.state != "pending":
        raise DemoError(f"the run is {run.state}: there is no pending approval to decide")
    rt.approvals.resolve(wait.request_id, DECISIONS[approve], approver)
    files = RunFiles(root, run_id)
    files.timeline.append(
        "decision", decision=DECISIONS[approve], approver=approver, request_id=wait.request_id
    )
    rt.engine.tick()  # the engine polls the port: a granted wait re-queues the run
    after = snapshot(rt.engine, run_id)
    files.timeline.append("snapshot", label="after_decision", **after)
    return after


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="durable_demo.decide", description=__doc__)
    p.add_argument("--run", required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--approve", dest="approve", action="store_true")
    mode.add_argument("--deny", dest="approve", action="store_false")
    p.add_argument("--as", dest="approver", required=True, help="approver id")
    p.add_argument("--lease-ttl-s", type=float, default=DEFAULT_LEASE_TTL_S)
    return p


def main() -> int:
    args = build_parser().parse_args()
    rt = postgres_runtime(args.lease_ttl_s)
    print(json.dumps(decide(rt, ROOT, args.run, args.approve, args.approver)))
    return 0


if __name__ == "__main__":
    run_cli(main)
