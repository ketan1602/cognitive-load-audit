"""Helper CLI for the throwaway identity provider.

  python -m study.features.mcp.idp up --image IMAGE [--export]
  python -m study.features.mcp.idp status
  python -m study.features.mcp.idp down

`up` starts the container on a free 127.0.0.1 port and creates the realm. The bootstrap admin
secret is generated here, used once and dropped. With --export the agent clients' settings are
written to stdout as shell exports, so `eval "$(... up --export)"` sets them without a file."""

from __future__ import annotations

import argparse
import os
import secrets
import sys

import httpx

from study.features.mcp import idp_docker as docker
from study.features.mcp.idp_realm import RealmAccess, create_realm
from study.features.mcp.vocab import (
    ENV_CLIENT_ID,
    ENV_CLIENT_SECRET,
    ENV_IMAGE,
    ENV_ISSUER,
    ENV_SHORT_ID,
    ENV_SHORT_SECRET,
    REALM,
)


def bring_up(image: str) -> RealmAccess:
    port, admin_secret = docker.free_port(), secrets.token_urlsafe(32)
    docker.start(image, port, admin_secret)
    base = f"http://127.0.0.1:{port}"
    try:
        docker.wait_ready(base)
        return create_realm(base, admin_secret)
    except Exception:
        docker.remove()
        raise


def exports(access: RealmAccess) -> str:
    pairs = {
        ENV_ISSUER: access.issuer,
        ENV_CLIENT_ID: access.client_id,
        ENV_CLIENT_SECRET: access.client_secret,
        ENV_SHORT_ID: access.short_id,
        ENV_SHORT_SECRET: access.short_secret,
    }
    return "\n".join(f"export {name}='{value}'" for name, value in pairs.items())


def _status() -> int:
    port = docker.published_port() if docker.exists() else None
    if port is None:
        sys.stderr.write("down: no container\n")
        return 1
    url = f"http://127.0.0.1:{port}/realms/{REALM}/.well-known/openid-configuration"
    try:
        ready = httpx.get(url, timeout=3).status_code == 200
    except httpx.HTTPError:
        ready = False
    sys.stderr.write(f"{'up' if ready else 'starting'}: 127.0.0.1:{port} realm {REALM}\n")
    return 0 if ready else 1


def _up(args) -> int:
    access = bring_up(args.image or os.environ.get(ENV_IMAGE, ""))
    sys.stderr.write(f"up: issuer {access.issuer}\n")
    if args.export:
        sys.stdout.write(exports(access) + "\n")
    return 0


def _down(_args) -> int:
    sys.stderr.write("removed\n" if docker.remove() else "nothing to remove\n")
    return 0


COMMANDS = {"up": _up, "status": lambda _a: _status(), "down": _down}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="study.features.mcp.idp")
    parser.add_argument("command", choices=sorted(COMMANDS))
    parser.add_argument("--image", default="")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args(argv)
    try:
        return COMMANDS[args.command](args)
    except docker.IdpError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
