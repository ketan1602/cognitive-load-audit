"""Helpers for the MCP feature tests: a local signing key, token minting, and a small fake
identity provider (discovery, JWKS, client credentials, token exchange) so the whole arm runs
offline. Its tokens are real signed JWTs; only the issuing service is local."""

from __future__ import annotations

import contextlib
import functools
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import pytest

jwt = pytest.importorskip("jwt")  # the feature's server and these tests need the JWT library
pytest.importorskip("cryptography")
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

STUDY_TESTS = Path(__file__).resolve().parents[2] / "study"
if str(STUDY_TESTS) not in sys.path:
    sys.path.insert(0, str(STUDY_TESTS))

from study.features.mcp.vocab import AUDIENCE, SCOPE_READ, SCOPE_WRITE  # noqa: E402

KID = "test-key"
EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"


def new_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def mint(key, issuer: str, aud=AUDIENCE, scope: str = SCOPE_READ, ttl: float = 300, **extra) -> str:
    now = int(time.time())
    claims = {"iss": issuer, "aud": aud, "scope": scope, "iat": now, "exp": now + ttl, **extra}
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": KID})


class FakeIdp:
    """Issues signed tokens. `allowed` bounds the scopes an exchange may grant."""

    def __init__(self, key, allowed=(SCOPE_READ, SCOPE_WRITE), lifetime: int = 300) -> None:
        self.key, self.allowed, self.lifetime = key, set(allowed), lifetime
        self.exchanges: list[dict] = []
        idp = self
        self._http = ThreadingHTTPServer(("127.0.0.1", 0), type("H", (_Handler,), {"idp": idp}))
        self._thread = threading.Thread(target=self._http.serve_forever, daemon=True)

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self._http.server_address[1]}"

    @property
    def issuer(self) -> str:
        return self.base + "/realms/t"

    def start(self) -> FakeIdp:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._http.shutdown()
        self._http.server_close()

    def jwks(self) -> dict:
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        return {"keys": [{**jwk, "kid": KID, "alg": "RS256", "use": "sig"}]}

    def token(self, form: dict) -> tuple[int, dict]:
        grant = form.get("grant_type", "")
        if grant == "client_credentials":
            return 200, self._reply(mint(self.key, self.issuer, aud=["account"], scope=""))
        if grant != EXCHANGE:
            return 400, {"error": "unsupported_grant_type"}
        self.exchanges.append(form)
        asked = set(form.get("scope", "").split())
        if not asked or not asked <= self.allowed:
            return 400, {"error": "invalid_scope"}
        scope = " ".join(sorted(asked))
        return 200, self._reply(mint(self.key, self.issuer, form["audience"], scope))

    def _reply(self, token: str) -> dict:
        return {"access_token": token, "token_type": "Bearer", "expires_in": self.lifetime}


class _Handler(BaseHTTPRequestHandler):
    idp: FakeIdp

    def log_message(self, format, *args) -> None:  # noqa: A002
        return None

    def _json(self, status: int, body: dict) -> None:
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.endswith("openid-configuration"):
            self._json(200, {
                "issuer": self.idp.issuer, "token_endpoint": self.idp.base + "/token",
                "jwks_uri": self.idp.base + "/jwks",
            })  # fmt: skip
        else:
            self._json(200, self.idp.jwks())

    def do_POST(self) -> None:  # noqa: N802
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        form = {k: v[0] for k, v in parse_qs(raw).items()}
        self._json(*self.idp.token(form))


@functools.lru_cache(maxsize=1)
def signing_key():
    return new_key()


@contextlib.contextmanager
def serving_idp(**kw):
    """A started FakeIdp with a clean discovery cache before and after."""
    from harness_core.kernel.auth import clear_discovery_cache

    clear_discovery_cache()
    idp = FakeIdp(signing_key(), **kw).start()
    try:
        yield idp
    finally:
        idp.stop()
        clear_discovery_cache()


def configure(monkeypatch, issuer: str) -> None:
    """Point the arm at an identity provider through the environment, as the owner does."""
    from study.features.mcp.vocab import ENV_CLIENT_ID, ENV_CLIENT_SECRET, ENV_ISSUER

    monkeypatch.setenv(ENV_ISSUER, issuer)
    monkeypatch.setenv(ENV_CLIENT_ID, "agent")
    monkeypatch.setenv(ENV_CLIENT_SECRET, "throwaway-" + "x" * 16)


class Seen:
    """A scripted provider that also records the tool names it was offered."""

    def __init__(self, *replies) -> None:
        from study_fakes import Scripted

        self.inner, self.tool_names = Scripted(*replies), []

    def complete(self, messages, tools):
        self.tool_names.append([t["function"]["name"] for t in tools])
        return self.inner.complete(messages, tools)
