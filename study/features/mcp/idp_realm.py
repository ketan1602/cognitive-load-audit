"""Create the throwaway realm through the admin API: an audience resource client, two scopes
(read, read-write) that carry that audience, and confidential agent clients that may exchange
their own token (RFC 8693) for a token for the resource client with a narrower scope."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field

import httpx

from study.features.mcp.idp_docker import ADMIN_USER, IdpError
from study.features.mcp.vocab import (
    AGENT_CLIENT,
    AUDIENCE,
    REALM,
    SCOPE_READ,
    SCOPE_WRITE,
    SHORT_CLIENT,
    SHORT_LIFESPAN_SECONDS,
)

TIMEOUT = 20.0


@dataclass
class RealmAccess:
    """What a caller needs after setup. The secrets live in memory only."""

    issuer: str
    client_id: str
    client_secret: str = field(repr=False)
    short_id: str
    short_secret: str = field(repr=False)


def _check(reply: httpx.Response, step: str) -> httpx.Response:
    if reply.status_code >= 300:
        raise IdpError(f"admin API step '{step}' failed with status {reply.status_code}")
    return reply


def _admin_headers(base: str, admin_secret: str) -> dict[str, str]:
    reply = httpx.post(
        f"{base}/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password", "client_id": "admin-cli",
            "username": ADMIN_USER, "password": admin_secret,
        },
        timeout=TIMEOUT,
    )  # fmt: skip
    token = _check(reply, "admin login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _scope(name: str) -> dict:
    mapper = {
        "name": "audience-" + AUDIENCE,
        "protocol": "openid-connect",
        "protocolMapper": "oidc-audience-mapper",
        "config": {
            "included.client.audience": AUDIENCE,
            "access.token.claim": "true",
            "id.token.claim": "false",
        },
    }
    return {
        "name": name,
        "protocol": "openid-connect",
        "attributes": {"include.in.token.scope": "true", "display.on.consent.screen": "false"},
        "protocolMappers": [mapper],
    }


def _agent(client_id: str, secret: str, lifespan: int | None) -> dict:
    attributes = {"standard.token.exchange.enabled": "true"}
    if lifespan:
        attributes["access.token.lifespan"] = str(lifespan)
    return {
        "clientId": client_id,
        "secret": secret,
        "publicClient": False,
        "serviceAccountsEnabled": True,
        "standardFlowEnabled": False,
        "directAccessGrantsEnabled": False,
        "clientAuthenticatorType": "client-secret",
        "attributes": attributes,
        "optionalClientScopes": [SCOPE_READ, SCOPE_WRITE],
    }


def _scope_ids(api: httpx.Client) -> dict[str, str]:
    scopes = _check(api.get("/client-scopes"), "list scopes").json()
    return {s["name"]: s["id"] for s in scopes}


def _attach_scopes(api: httpx.Client, client_id: str) -> None:
    found = _check(api.get("/clients", params={"clientId": client_id}), "find client").json()
    uuid, ids = found[0]["id"], _scope_ids(api)
    for name in (SCOPE_READ, SCOPE_WRITE):
        _check(api.put(f"/clients/{uuid}/optional-client-scopes/{ids[name]}"), "attach scope")


def create_realm(base: str, admin_secret: str) -> RealmAccess:
    headers = _admin_headers(base, admin_secret)
    root = httpx.Client(base_url=f"{base}/admin/realms", headers=headers, timeout=TIMEOUT)
    with root:
        _check(
            root.post("", json={"realm": REALM, "enabled": True, "sslRequired": "none"}), "realm"
        )
    api = httpx.Client(base_url=f"{base}/admin/realms/{REALM}", headers=headers, timeout=TIMEOUT)
    agent, short = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    with api:
        for name in (SCOPE_READ, SCOPE_WRITE):
            _check(api.post("/client-scopes", json=_scope(name)), "scope " + name)
        _check(api.post("/clients", json={"clientId": AUDIENCE, "publicClient": False}), "resource")
        for client_id, secret, life in (
            (AGENT_CLIENT, agent, None),
            (SHORT_CLIENT, short, SHORT_LIFESPAN_SECONDS),
        ):
            _check(api.post("/clients", json=_agent(client_id, secret, life)), "client")
            _attach_scopes(api, client_id)
    issuer = f"{base}/realms/{REALM}"
    return RealmAccess(issuer, AGENT_CLIENT, agent, SHORT_CLIENT, short)
