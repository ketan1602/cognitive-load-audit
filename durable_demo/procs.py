"""The real thing: every step is an OS process (`python -m durable_demo.<name>`), run from the
repository root. The environment (database and model variables) is inherited, never read here."""

import subprocess
import sys
from pathlib import Path

from .errors import DemoError
from .runtime import Runtime
from .settings import REPO


class SubprocessDriver:
    def __init__(
        self,
        rt: Runtime,
        root: Path,
        seed: int,
        difficulty: str,
        approver: str,
        lease_ttl_s: float,
        max_approval_rounds: int = 3,
    ) -> None:
        self.rt, self.root = rt, root
        self._seed, self._difficulty = seed, difficulty
        self._approver, self._ttl = approver, lease_ttl_s
        self._rounds = max_approval_rounds

    def _argv(self, module: str, *args) -> list[str]:
        return [sys.executable, "-m", f"durable_demo.{module}", *map(str, args)]

    def _run(self, module: str, *args) -> str:
        done = subprocess.run(
            self._argv(module, *args), cwd=REPO, stdout=subprocess.PIPE, text=True, check=False
        )
        if done.returncode != 0:
            raise DemoError(f"durable_demo.{module} exited with {done.returncode}")
        return done.stdout.strip()

    def submit(self, approval_timeout_s: float) -> str:
        out = self._run(
            "submit", "--seed", self._seed, "--difficulty", self._difficulty,
            "--approval-timeout-s", approval_timeout_s, "--lease-ttl-s", self._ttl,
        )  # fmt: skip
        return out.splitlines()[-1]

    def _worker_args(self, run_id: str, worker_id: str, wait_s: float) -> tuple:
        return (
            "--run", run_id, "--id", worker_id, "--lease-ttl-s", self._ttl, "--wait-s", wait_s,
            "--max-approval-rounds", self._rounds,
        )  # fmt: skip

    def worker(self, run_id: str, worker_id: str, wait_s: float) -> None:
        self._run("worker", *self._worker_args(run_id, worker_id, wait_s))

    def spawn(self, run_id: str, worker_id: str, wait_s: float) -> subprocess.Popen:
        argv = self._argv("worker", *self._worker_args(run_id, worker_id, wait_s))
        return subprocess.Popen(argv, cwd=REPO)

    def decide(self, run_id: str, approve: bool) -> None:
        flag = "--approve" if approve else "--deny"
        self._run("decide", "--run", run_id, flag, "--as", self._approver)
