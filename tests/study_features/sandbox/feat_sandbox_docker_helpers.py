"""Shared helpers for the real-container tests: docker access, the skip rule, the fixture."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

IMAGE = "python:3.12-slim"  # cached locally; never pulled
LIMITS = {"memory": "128m", "pids": 32}


def docker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", *args], check=False, capture_output=True, text=True, timeout=60
    )


def ready() -> bool:
    try:
        return docker("info").returncode == 0 and docker("image", "inspect", IMAGE).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


SKIP = pytest.mark.skipif(not ready(), reason=f"needs a docker daemon and local {IMAGE}")


def leftovers(owner: str) -> list[str]:
    flt = f"label=harness.sandbox.owner={owner}"
    return docker("ps", "-a", "--filter", flt, "--format", "{{.Names}}").stdout.split()


def digest(directory: str) -> dict[str, str]:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(directory).iterdir())
    }
