"""JWT validation and the server's door, offline, with a locally generated signing key."""

import base64
import hashlib
import hmac
import json

import pytest
from cryptography.hazmat.primitives import serialization
from feat_mcp_support import KID, jwt, mint, new_key, signing_key

from study.features.mcp.guard import FORBIDDEN, UNAUTHORIZED, Guard, bearer_of
from study.features.mcp.jwt_check import TokenRejected, TokenValidator
from study.features.mcp.vocab import AUDIENCE, SCOPE_READ, SCOPE_WRITE

ISSUER = "http://issuer.test/realms/t"
CALL_WRITE = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "fix"}}
CALL_READ = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "lookup"}}
LIST = {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}


@pytest.fixture
def rsa_key():
    return signing_key()


@pytest.fixture
def guard(rsa_key):
    validator = TokenValidator(ISSUER, AUDIENCE, lambda _token: rsa_key.public_key())
    return Guard(validator, write_tools={"fix", "wipe"})


def header(token: str) -> str:
    return f"Bearer {token}"


def test_valid_read_token_passes_for_a_read_call(guard, rsa_key):
    assert guard.check(header(mint(rsa_key, ISSUER)), CALL_READ) is None
    assert guard.check(header(mint(rsa_key, ISSUER)), LIST) is None


def test_no_header_or_a_malformed_one_is_401(guard):
    for value in (None, "", "Bearer", "Bearer ", "Basic abc", "token"):
        assert guard.check(value, LIST).status == UNAUTHORIZED


@pytest.mark.parametrize(
    ("claims", "reason"),
    [
        ({"aud": "other-service"}, "wrong audience"),
        ({"aud": ["account", "other"]}, "wrong audience"),
        ({"issuer": "http://evil.test/realms/t"}, "wrong issuer"),
        ({"ttl": -5}, "token expired"),
        ({"aud": None}, "missing claim"),
    ],
)
def test_bad_claims_are_401_with_a_fixed_reason(guard, rsa_key, claims, reason):
    claims = {"issuer": ISSUER, **claims}
    refused = guard.check(header(mint(rsa_key, **claims)), LIST)
    assert (refused.status, refused.reason) == (UNAUTHORIZED, reason)


def test_signature_from_another_key_is_401(guard):
    forged = mint(new_key(), ISSUER)
    assert guard.check(header(forged), LIST).reason == "bad signature"


def _b64(data: bytes) -> bytes:
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def _hs256_with_public_key(claims: dict, public_pem: bytes) -> str:
    """The classic algorithm-confusion token: HMAC signed with the public key as the secret."""
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": KID}).encode())
    body = _b64(json.dumps(claims).encode())
    sig = hmac.new(public_pem, head + b"." + body, hashlib.sha256).digest()
    return (head + b"." + body + b"." + _b64(sig)).decode()


def test_unsigned_and_symmetric_tokens_are_refused(guard, rsa_key):
    claims = {"iss": ISSUER, "aud": AUDIENCE, "scope": SCOPE_READ, "exp": 9_999_999_999}
    unsigned = jwt.encode(claims, key=None, algorithm="none")
    pem = rsa_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    symmetric = _hs256_with_public_key(claims, pem)
    for token in (unsigned, symmetric, "not.a.jwt", "x"):
        assert guard.check(header(token), LIST).status == UNAUTHORIZED


def test_read_only_scope_cannot_call_a_write_tool(guard, rsa_key):
    token = mint(rsa_key, ISSUER, scope=SCOPE_READ)
    refused = guard.check(header(token), CALL_WRITE)
    assert (refused.status, refused.reason) == (FORBIDDEN, "scope missing")
    assert "insufficient_scope" in refused.challenge()


def test_read_write_scope_may_call_a_write_tool(guard, rsa_key):
    token = mint(rsa_key, ISSUER, scope=f"{SCOPE_READ} {SCOPE_WRITE}")
    assert guard.check(header(token), CALL_WRITE) is None


def test_a_token_without_the_read_scope_is_forbidden_everywhere(guard, rsa_key):
    token = mint(rsa_key, ISSUER, scope=SCOPE_WRITE)
    assert guard.check(header(token), LIST).status == FORBIDDEN
    assert guard.check(header(mint(rsa_key, ISSUER, scope="")), LIST).status == FORBIDDEN


def test_bearer_parsing_and_validator_arguments():
    assert bearer_of("Bearer abc") == "abc" and bearer_of("bearer  abc ") == "abc"
    assert bearer_of("Bearer") is None
    with pytest.raises(ValueError):
        TokenValidator("", AUDIENCE, lambda _t: None)
    with pytest.raises(TokenRejected):
        TokenValidator(ISSUER, AUDIENCE, lambda _t: None).scopes("junk")
