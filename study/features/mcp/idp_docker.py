"""Container lifecycle of the throwaway identity provider. Everything runs through the docker CLI;
the bootstrap secret travels in the child's environment only (never argv, never a file)."""

from __future__ import annotations

import os
import socket
import subprocess
import time
import urllib.error
import urllib.request

from study.features.mcp.vocab import CONTAINER

ADMIN_USER = "eng11-admin"
ADMIN_SECRET_ENV = "KC_BOOTSTRAP_ADMIN_PASSWORD"  # noqa: S105 - the variable's name, not a value
BOOT_SECONDS = 180


class IdpError(RuntimeError):
    """A lifecycle step failed; the message never carries a secret."""


def _docker(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(  # noqa: S603
        ["docker", *args], capture_output=True, text=True, env=env, check=False
    )


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def exists() -> bool:
    return CONTAINER in _docker("ps", "-a", "--format", "{{.Names}}").stdout.split()


def published_port() -> int | None:
    out = _docker("port", CONTAINER, "8080/tcp").stdout.strip().splitlines()
    return int(out[0].rsplit(":", 1)[1]) if out else None


def start(image: str, port: int, admin_secret: str) -> None:
    if not image:
        raise IdpError("the identity provider image is not set (use --image or the env var)")
    if exists():
        raise IdpError(f"container {CONTAINER} already exists; run 'down' first")
    env = {**os.environ, ADMIN_SECRET_ENV: admin_secret}
    done = _docker(
        "run", "-d", "--pull", "never", "--name", CONTAINER,
        "-p", f"127.0.0.1:{port}:8080",
        "-e", f"KC_BOOTSTRAP_ADMIN_USERNAME={ADMIN_USER}", "-e", ADMIN_SECRET_ENV,
        image, "start-dev",
        env=env,
    )  # fmt: skip
    if done.returncode != 0:
        raise IdpError("docker run failed: " + done.stderr.strip().splitlines()[-1][:200])


def wait_ready(base: str, seconds: int = BOOT_SECONDS) -> None:
    url = f"{base}/realms/master/.well-known/openid-configuration"
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as reply:  # noqa: S310 - loopback
                if reply.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            time.sleep(1.5)
    raise IdpError(f"the identity provider did not become ready within {seconds}s")


def remove() -> bool:
    """Force-remove the container; True when there was one."""
    if not exists():
        return False
    done = _docker("rm", "-f", "-v", CONTAINER)
    if done.returncode != 0:
        raise IdpError("docker rm failed")
    return True
