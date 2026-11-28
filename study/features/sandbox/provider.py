"""The kernel's DockerProvider with the exported data mounted read-only.

Everything else is the kernel's: `run_args` gives the isolation flags (no network, all
capabilities dropped, no-new-privileges, pids/memory/cpu limits, read-only root filesystem with
tmpfs scratch, non-root user, no image pull). The only differences are the container name prefix
(`eng11-sandbox-`, so leftovers are findable) and one read-only bind mount of the data directory,
which the kernel provider deliberately has no way to express. The mount holds generated export
files only: no secrets, no truth, no symlinks."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from harness_core.kernel.sandboxes import DockerProvider, SandboxConfigError
from harness_core.kernel.sandboxes.docker_args import run_args
from harness_core.kernel.sandboxes.docker_handle import DockerHandle
from harness_core.kernel.sandboxes.errors import SandboxCreateError, SandboxTimeout
from harness_core.logger import get_logger

log = get_logger(__name__)
NAME_PREFIX = "eng11-sandbox-"
DATA_MOUNT = "/data"
_SAFE_PATH = re.compile(r"^/[A-Za-z0-9_./+@=-]+$")  # no comma, colon, quote or space in --mount


class MountedDockerProvider(DockerProvider):
    def __init__(self, data_dir: Path, image: str | None = None, **kw) -> None:
        super().__init__(image, **kw)
        self.data_dir = str(Path(data_dir).resolve())  # the host directory mounted read-only
        self.created = 0  # containers this provider has started
        if not _SAFE_PATH.match(self.data_dir):
            raise SandboxConfigError("data directory path has characters a mount cannot carry")

    @property
    def owner(self) -> str:
        """The label value every container of this provider carries (to find its leftovers)."""
        return self._owner

    def preflight(self) -> None:
        """Fail loudly before the run: the daemon must answer and the image must be local."""
        self.ping()
        if self._cli(["image", "inspect", self.config.image]).exit_code != 0:
            raise SandboxCreateError("sandbox image is not present locally (nothing is pulled)")

    def _args(self, name: str) -> list[str]:
        args = run_args(self.config, name, self._owner, network=False)  # never a network
        cut = args.index("--entrypoint")
        mount = f"type=bind,src={self.data_dir},dst={DATA_MOUNT},readonly"
        return [*args[:cut], "--mount", mount, *args[cut:]]

    def create(self, *, network: bool = False) -> DockerHandle:
        name = f"{NAME_PREFIX}{uuid.uuid4().hex[:16]}"
        try:
            res = self._cli(self._args(name), 120.0)
        except SandboxTimeout as exc:
            self._discard(name)
            raise SandboxCreateError("docker run timed out") from exc
        if res.exit_code != 0:
            self._discard(name)
            raise self._classify(res)
        self.created += 1
        log.info("sandbox_created", container=name, network=False)
        return DockerHandle(self.config, name, self._io_timeout)
