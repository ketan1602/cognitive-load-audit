"""`python -m durable_demo.submit`: create the run in Postgres and store its payloads on disk.
Prints the run id. Creates the engine schema (additive, idempotent) when it is absent."""

import argparse
import secrets
from datetime import UTC, datetime
from pathlib import Path

from harness_core.bridge import DirectoryPayloads
from harness_core.engine import Budget

from .cli import run_cli
from .files import RunFiles, RunSpec
from .runtime import Runtime, postgres_runtime
from .scenario import load_scenario, task_text
from .settings import (
    ACTOR,
    DEFAULT_APPROVAL_TIMEOUT_S,
    DEFAULT_DIFFICULTY,
    DEFAULT_LEASE_TTL_S,
    DEFAULT_SEED,
    MODE,
    ROOT,
    STEP_BUDGET,
    TOKEN_BUDGET,
    WORKFLOW,
)


def new_owner() -> str:
    """Unique per submit, so reruns never collide and every demo row is recognisable."""
    return f"durable-demo-{datetime.now(UTC):%Y%m%d%H%M%S}-{secrets.token_hex(2)}"


def submit(rt: Runtime, root: Path, spec: RunSpec) -> str:
    budget = Budget(max_steps=STEP_BUDGET, max_tokens=TOKEN_BUDGET)
    run = rt.engine.start_run(new_owner(), ACTOR, WORKFLOW, budget)
    files = RunFiles(root, run.run_id)
    files.save_spec(spec)
    payloads = DirectoryPayloads(files.dir, lambda run_id: None)  # tasks only; no capabilities
    payloads.put_task(run.run_id, task_text(load_scenario(spec)))
    files.timeline.append(
        "submitted", owner=run.owner, actor=run.actor, seed=spec.seed, difficulty=spec.difficulty,
        mode=spec.mode, approval_timeout_s=spec.approval_timeout_s,
    )  # fmt: skip
    return run.run_id


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="durable_demo.submit", description=__doc__)
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p.add_argument("--difficulty", default=DEFAULT_DIFFICULTY)
    p.add_argument("--approval-timeout-s", type=float, default=DEFAULT_APPROVAL_TIMEOUT_S)
    p.add_argument("--lease-ttl-s", type=float, default=DEFAULT_LEASE_TTL_S)
    return p


def main() -> int:
    args = build_parser().parse_args()
    spec = RunSpec(args.seed, args.difficulty, MODE, args.approval_timeout_s)
    print(submit(postgres_runtime(args.lease_ttl_s, migrate_schema=True), ROOT, spec))
    return 0


if __name__ == "__main__":
    run_cli(main)
