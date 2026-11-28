"""Sandbox settings from the environment. There is no default image: a missing or malformed
setting is a loud SandboxConfigError, never a silent fallback to something else."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from harness_core.kernel.sandboxes import SandboxConfigError
from harness_core.kernel.sandboxes.docker_config import IMAGE_ENV, resolve_image

TIMEOUT_ENV = "HARNESS_SANDBOX_TIMEOUT_S"
DEFAULT_TIMEOUT_S = 30.0  # one analysis run; a limit, not an address or a credential
_LIMITS = (  # variable -> (DockerProvider argument, converter): the kernel's own variable names
    ("HARNESS_SANDBOX_MEMORY", "memory", str),
    ("HARNESS_SANDBOX_CPUS", "cpus", float),
    ("HARNESS_SANDBOX_PIDS", "pids", int),
)


@dataclass(frozen=True)
class SandboxSettings:
    image: str
    timeout: float = DEFAULT_TIMEOUT_S
    limits: Mapping[str, object] = field(default_factory=dict)


def _convert(name: str, convert: Callable, value: str):
    try:
        return convert(value)
    except ValueError as exc:
        raise SandboxConfigError(f"{name} is not a valid {convert.__name__}") from exc


def settings_from_env(environ: Mapping[str, str] | None = None) -> SandboxSettings:
    env = os.environ if environ is None else environ
    image = resolve_image(None, env)  # raises SandboxConfigError naming HARNESS_SANDBOX_IMAGE
    limits = {arg: _convert(var, conv, env[var]) for var, arg, conv in _LIMITS if env.get(var)}
    timeout = _convert(TIMEOUT_ENV, float, env[TIMEOUT_ENV]) if env.get(TIMEOUT_ENV) else None
    if timeout is not None and timeout <= 0:
        raise SandboxConfigError(f"{TIMEOUT_ENV} must be positive")
    return SandboxSettings(image, timeout or DEFAULT_TIMEOUT_S, limits)


__all__ = ["IMAGE_ENV", "SandboxSettings", "settings_from_env"]
