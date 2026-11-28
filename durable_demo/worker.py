"""`python -m durable_demo.worker --run ID --id A`: claim the run and drive the agent with the live
model until it ends or needs an approval (the engine wait is registered and the process exits 0,
the lease released). A later `--id B` is a new process: new fencing epoch, resume from checkpoint.
Run from the repository root with the model and database variables in the environment."""

import argparse
import json

from harness_core.kernel.provider import OpenAICompatProvider

from .capabilities import ProviderFactory
from .cli import run_cli
from .runtime import postgres_runtime
from .settings import DEFAULT_LEASE_TTL_S, ROOT
from .worker_core import run_worker


def live_provider_factory() -> ProviderFactory:
    """The live model from LLM_* (values are never read here, printed or logged)."""
    from common import live

    live.load_env()
    live.require()
    return lambda: OpenAICompatProvider.from_env(max_tokens=8192)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="durable_demo.worker", description=__doc__)
    p.add_argument("--run", required=True)
    p.add_argument("--id", required=True, help="worker id, for example A or B")
    p.add_argument("--lease-ttl-s", type=float, default=DEFAULT_LEASE_TTL_S)
    p.add_argument("--max-approval-rounds", type=int, default=3)
    p.add_argument("--wait-s", type=float, default=120.0, help="how long to wait for a claim")
    return p


def main() -> int:
    args = build_parser().parse_args()
    factory = live_provider_factory()
    rt = postgres_runtime(args.lease_ttl_s)
    result = run_worker(
        rt, ROOT, args.run, args.id, factory, args.lease_ttl_s, args.wait_s,
        max_approval_rounds=args.max_approval_rounds,
    )  # fmt: skip
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    run_cli(main)
