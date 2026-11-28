"""The server's door: what a request must carry before any JSON-RPC message is looked at.
Every request needs a valid bearer token with the read scope; a call to a write tool also needs
the write scope. The scope rule lives here, so the tool code never sees an unauthorised call."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from study.features.mcp.jwt_check import TokenRejected, TokenValidator
from study.features.mcp.vocab import SCOPE_READ, SCOPE_WRITE

UNAUTHORIZED, FORBIDDEN = 401, 403


@dataclass(frozen=True)
class Refusal:
    status: int
    reason: str

    def challenge(self) -> str:
        kind = "insufficient_scope" if self.status == FORBIDDEN else "invalid_token"
        return f'Bearer error="{kind}"'


def bearer_of(header: str | None) -> str | None:
    parts = (header or "").split(" ", 1)
    ok = len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip()
    return parts[1].strip() if ok else None


class Guard:
    def __init__(self, validator: TokenValidator, write_tools: Collection[str]) -> None:
        self._validator, self._write_tools = validator, frozenset(write_tools)

    def _needed(self, message: Any) -> str:
        params = message.get("params") if isinstance(message, dict) else None
        is_call = isinstance(message, dict) and message.get("method") == "tools/call"
        name = params.get("name") if is_call and isinstance(params, Mapping) else None
        return SCOPE_WRITE if name in self._write_tools else SCOPE_READ

    def check(self, authorization: str | None, message: Any = None) -> Refusal | None:
        """None when the request may proceed; otherwise the refusal to send."""
        token = bearer_of(authorization)
        if token is None:
            return Refusal(UNAUTHORIZED, "no bearer token")
        try:
            scopes = self._validator.scopes(token)
        except TokenRejected as exc:
            return Refusal(UNAUTHORIZED, exc.reason)
        if not {SCOPE_READ, self._needed(message)} <= scopes:
            return Refusal(FORBIDDEN, "scope missing")
        return None
