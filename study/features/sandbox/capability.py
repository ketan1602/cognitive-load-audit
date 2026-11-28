"""The analysis capability of one run: exports the scenario data, owns the container client and
counts what happened. The container is created lazily on the first analysis call (a run that
never analyses costs no container) and reused for the following calls. After a timeout or a
sandbox failure the kernel client is closed for good, so the next call starts a fresh container."""

from __future__ import annotations

import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from harness_core.kernel.sandboxes import SandboxClient, SandboxError
from harness_core.kernel.sandboxes.client import TIMEOUT_EXIT
from harness_core.kernel.textutil import truncate
from harness_core.kernel.tools import ToolError
from harness_core.logger import get_logger

from study.features.sandbox.config import SandboxSettings
from study.features.sandbox.counters import Counters
from study.features.sandbox.export import describe, export_scenario
from study.features.sandbox.provider import MountedDockerProvider

log = get_logger(__name__)
STDOUT_CAP = 6000  # characters returned to the model
STDERR_CAP = 2000
WIRE_CAP = 200_000  # bytes read from the container before the character caps apply


class SandboxAnalysis:
    def __init__(self, provider: MountedDockerProvider, settings, seed_dir: Path, files: str):
        self._provider, self._settings, self._seed = provider, settings, seed_dir
        self.files = files  # the exported files and columns, for the tool description
        self.counters = Counters()
        self._client: SandboxClient | None = None

    @property
    def provider(self) -> MountedDockerProvider:
        return self._provider

    def _box(self) -> SandboxClient:
        if self._client is None:
            self._client = SandboxClient(
                self._provider,
                self._seed,  # an empty directory: the data arrives by the read-only mount
                timeout=self._settings.timeout,
                max_output_bytes=WIRE_CAP,
            )
        return self._client

    def _drop(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            client.close()

    def run(self, code: str) -> str:
        started = time.monotonic()
        try:
            res = self._box().run_code(code)
        except SandboxError as exc:
            self.counters.infra_errors += 1
            log.error("sandbox_run_failed", error_type=type(exc).__name__)
            self._reset_after_failure()
            raise ToolError("the analysis sandbox failed; use the other tools") from exc
        finally:
            self.counters.elapsed += time.monotonic() - started
        return self._account(res)

    def _reset_after_failure(self) -> None:
        try:
            self._drop()
        except SandboxError as exc:
            log.error("sandbox_close_failed", error_type=type(exc).__name__)

    def _account(self, res) -> str:
        timed_out = res.exit_code == TIMEOUT_EXIT and res.stderr.startswith("timed out after")
        self.counters.runs += 1
        self.counters.timeouts += timed_out
        self.counters.errors += res.exit_code != 0 and not timed_out
        if timed_out:
            self._reset_after_failure()  # the kernel client closed itself; start fresh next time
        text = (
            f"exit_code: {res.exit_code}\nstdout:\n{truncate(res.stdout, STDOUT_CAP)}"
            f"\nstderr:\n{truncate(res.stderr, STDERR_CAP)}"
        )
        self.counters.output_chars += len(text)
        log.info("sandbox_run", exit_code=res.exit_code, timed_out=timed_out, chars=len(text))
        return text

    def controls(self) -> dict:
        return self.counters.as_controls(self._provider.created)

    def close(self) -> None:
        try:
            self._drop()
        finally:
            self._provider.remove_leaked()  # this provider's own containers only


@contextmanager
def open_analysis(
    scenario, family_name: str, settings: SandboxSettings
) -> Iterator[SandboxAnalysis]:
    """Export the data, check the runtime, and always remove the container on the way out."""
    with tempfile.TemporaryDirectory(prefix="eng11-sandbox-run-") as base:
        data, seed = Path(base) / "data", Path(base) / "seed"
        data.mkdir()
        seed.mkdir()
        tables = export_scenario(scenario, family_name, data)
        provider = MountedDockerProvider(data, settings.image, **settings.limits)
        provider.preflight()
        analysis = SandboxAnalysis(provider, settings, seed, describe(tables))
        try:
            yield analysis
        finally:
            analysis.close()
