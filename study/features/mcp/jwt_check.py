"""Bearer JWT validation: signature against the issuer's keys, issuer, audience, expiry and the
scopes the token carries. Only asymmetric algorithms are accepted, so a token can never be
verified with a key the attacker chose or with a shared secret."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import jwt

ALGORITHMS = ("RS256", "RS384", "RS512", "ES256", "ES384", "PS256")
KeyFor = Callable[[str], Any]  # token -> verification key


class TokenRejected(Exception):
    """The token is not acceptable; `reason` is a short fixed phrase, never token content."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


_REASONS = (
    (jwt.ExpiredSignatureError, "token expired"),
    (jwt.InvalidAudienceError, "wrong audience"),
    (jwt.InvalidIssuerError, "wrong issuer"),
    (jwt.InvalidSignatureError, "bad signature"),
    (jwt.MissingRequiredClaimError, "missing claim"),
)


def _reason(exc: jwt.PyJWTError) -> str:
    return next((text for kind, text in _REASONS if isinstance(exc, kind)), "invalid token")


class TokenValidator:
    def __init__(self, issuer: str, audience: str, key_for: KeyFor, leeway: float = 0.0) -> None:
        if not issuer or not audience:
            raise ValueError("TokenValidator needs an issuer and an audience")
        self._issuer, self._audience = issuer, audience
        self._key_for, self._leeway = key_for, leeway

    def scopes(self, token: str) -> frozenset[str]:
        """The token's scopes when it is valid; TokenRejected otherwise."""
        try:
            claims = jwt.decode(
                token,
                self._key_for(token),
                algorithms=list(ALGORITHMS),
                audience=self._audience,
                issuer=self._issuer,
                leeway=self._leeway,
                options={"require": ["exp", "iss", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise TokenRejected(_reason(exc)) from None
        scope = claims.get("scope", "")
        return frozenset(scope.split()) if isinstance(scope, str) else frozenset()


def jwks_key_for(jwks_uri: str, timeout: float = 5.0) -> KeyFor:
    """Key lookup through the issuer's JWKS document (cached, refreshed on an unknown key id)."""
    client = jwt.PyJWKClient(jwks_uri, timeout=int(timeout), cache_keys=True)
    return lambda token: client.get_signing_key_from_jwt(token).key
