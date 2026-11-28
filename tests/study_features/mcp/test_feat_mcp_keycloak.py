"""Against the REAL throwaway identity provider (`python -m study.features.mcp.idp up --export`).
Skipped unless its settings are in the environment and it answers. Nothing here calls a model."""

import os
import time

import httpx
import pytest
from feat_mcp_support import jwt, mint, new_key
from harness_core.kernel.auth import (
    ClientCredentialsTokenSource,
    TokenError,
    TokenExchangeSource,
    clear_discovery_cache,
)
from harness_core.kernel.mcp import HttpTransport, McpClient
from study_fake_tools import DeviceCli, Fix, Lookup, Wipe
from study_replay import solve_and_replay

from study.families import get_family
from study.features.mcp.config import McpConfig
from study.features.mcp.guard import Guard
from study.features.mcp.jwt_check import TokenValidator, jwks_key_for
from study.features.mcp.rpc import McpRpc
from study.features.mcp.server import McpHttpServer
from study.features.mcp.vocab import (
    AUDIENCE,
    ENV_ISSUER,
    ENV_SHORT_ID,
    ENV_SHORT_SECRET,
    SCOPE_READ,
    SCOPE_WRITE,
)
from telco import fallout, noc
from telco.common.toollog import ToolLog

RW = f"{SCOPE_READ} {SCOPE_WRITE}"


def _reachable() -> bool:
    issuer = os.environ.get(ENV_ISSUER, "")
    if not issuer:
        return False
    try:
        url = issuer + "/.well-known/openid-configuration"
        return httpx.get(url, timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


pytestmark = pytest.mark.skipif(not _reachable(), reason="identity provider not reachable")


@pytest.fixture
def cfg():
    clear_discovery_cache()
    return McpConfig.from_env()


@pytest.fixture
def served(cfg):
    log = ToolLog()
    rpc = McpRpc([Lookup(log), Fix(log), Wipe(log), DeviceCli(log)], "telco", "all_read_only")
    validator = TokenValidator(cfg.issuer, AUDIENCE, jwks_key_for(cfg.jwks_uri))
    with McpHttpServer(rpc, Guard(validator, rpc.write_tools)) as server:
        yield server, log


def source(cfg, scope):
    first = ClientCredentialsTokenSource(cfg.token_url, cfg.client_id, cfg.client_secret)
    return first, TokenExchangeSource(
        cfg.token_url, cfg.client_id, cfg.client_secret, first, audience=AUDIENCE, scope=scope
    )


def rpc_post(server, token, method="tools/list", params=None):
    headers = {"Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return httpx.post(server.url, json=body, headers=headers, timeout=10).status_code


def claims(token: str) -> dict:
    return jwt.decode(token, options={"verify_signature": False})


def test_exchange_narrows_the_scope_and_sets_the_audience(cfg):
    first, read = source(cfg, SCOPE_READ)
    own = claims(first())
    assert AUDIENCE not in (own.get("aud") or []) and SCOPE_READ not in own.get("scope", "")
    got = claims(read())
    assert got["aud"] == AUDIENCE and set(got["scope"].split()) == {SCOPE_READ}
    wide = claims(source(cfg, RW)[1]())
    assert set(wide["scope"].split()) == {SCOPE_READ, SCOPE_WRITE}


def test_an_exchange_cannot_ask_for_a_scope_the_client_does_not_hold(cfg):
    with pytest.raises(TokenError) as caught:
        source(cfg, "telco:admin")[1]()
    assert caught.value.kind == "rejected"


def test_no_token_is_401(served):
    server, log = served
    assert rpc_post(server, None) == 401 and log.events == []


def test_the_agents_own_token_has_the_wrong_audience(cfg, served):
    server, log = served
    first, _ = source(cfg, SCOPE_READ)
    assert rpc_post(server, first(), "initialize") == 401 and log.events == []


def test_a_token_signed_by_another_key_is_refused(served):
    server, _log = served
    assert rpc_post(server, mint(new_key(), os.environ[ENV_ISSUER])) == 401


def test_read_token_works_for_reads_and_the_server_refuses_writes(cfg, served):
    server, log = served
    _, read = source(cfg, SCOPE_READ)
    with McpClient(HttpTransport(server.url, token_source=read, timeout=15)) as client:
        assert client.call_tool("lookup", {"key": "a-1"})["isError"] is False
    assert rpc_post(server, read(), "tools/call", {"name": "fix", "arguments": {}}) == 403
    assert [e.name for e in log.events] == ["lookup"] and server.refusals[403] == 1


def test_read_write_token_runs_a_write_tool(cfg, served):
    server, log = served
    _, wide = source(cfg, RW)
    with McpClient(HttpTransport(server.url, token_source=wide, timeout=15)) as client:
        assert client.call_tool("fix", {"target": "el-2"})["isError"] is False
    assert [(e.name, e.mutated) for e in log.events] == [("fix", True)]


def test_an_expired_token_is_refused(served):
    server, log = served
    short = McpConfig.from_env(None, ENV_SHORT_ID, ENV_SHORT_SECRET)
    token = source(short, SCOPE_READ)[1]()
    assert rpc_post(server, token) == 400  # the token passes; only the session is missing
    time.sleep(4.5)
    assert rpc_post(server, token) == 401 and log.events == []


@pytest.mark.parametrize("family_name", ["noc", "fallout"])
def test_a_scenario_runs_through_the_arm_against_the_real_provider(family_name):
    clear_discovery_cache()
    module = noc if family_name == "noc" else fallout
    make, mode = (
        (lambda: noc.generate(2, "medium", "act"), "act")
        if family_name == "noc"
        else (lambda: fallout.generate(2, "medium"), None)
    )
    row, direct = solve_and_replay(get_family(family_name), module, make, "harness_eval_mcp", mode)
    c = row["controls"]
    assert row["error"] is None and row["stop_reason"] == "verified" and direct["correct"]
    assert row["score"]["correct"] is True
    assert c["token_exchanges"] == 2 and c["mcp_auth_failures"] == 0 and c["mcp_calls"] > 0
