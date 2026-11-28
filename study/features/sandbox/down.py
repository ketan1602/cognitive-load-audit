"""The documented `down` command: force-remove every container named eng11-sandbox-*.

    python -m study.features.sandbox.down

Normal runs already remove their own container; this is the sweep for a killed run. It touches
only containers whose name starts with the feature prefix, never other sandboxes."""

from __future__ import annotations

import subprocess
import sys

from study.features.sandbox.provider import NAME_PREFIX

TIMEOUT_S = 60


def _docker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", *args], check=True, capture_output=True, text=True, timeout=TIMEOUT_S
    )


def leftover_names() -> list[str]:
    listed = _docker("ps", "-a", "--filter", f"name=^{NAME_PREFIX}", "--format", "{{.Names}}")
    return [n for n in listed.stdout.split() if n.startswith(NAME_PREFIX)]


def remove(names: list[str]) -> list[str]:
    """Force-remove the named containers; a name outside the feature prefix is refused."""
    if any(not n.startswith(NAME_PREFIX) for n in names):
        raise ValueError(f"refusing to remove a container outside {NAME_PREFIX}*")
    if names:
        _docker("rm", "-f", *names)
    return names


def down() -> list[str]:
    return remove(leftover_names())


def main() -> int:
    removed = down()
    sys.stdout.write(f"removed {len(removed)} container(s) named {NAME_PREFIX}*\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
