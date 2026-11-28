"""The in-process MCP server over HTTP, offline: protocol through the kernel client, refusals
through raw requests (no token, wrong audience, read-only scope on a write tool, expired token)."""

import httpx
import pytest
from feat_mcp_support import mint, signing_key
from harness_core.kernel.mcp import HttpTransport, McpClient, McpError
from harness_core.kernel.mcp.errors import CODE_AUTH
from study_fake_tools import DeviceCli, Fix, Lookup, Wipe

from study.features.mcp.guard import Guard
from study.features.mcp.jwt_check import TokenValidator
from study.features.mcp.rpc import McpRpc
from study.features.mcp.server import McpHttpServer
from study.features.mcp.vocab import AUDIENCE, SCOPE_READ, SCOPE_WRITE
from telco.common.toollog import ToolLog

ISSUER = "http://issuer.test/realms/t"
RW = f"{SCOPE_READ} {SCOPE_WRITE}"
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture
def rsa_key():
    return signing_key()


@pytest.fixture
def served(rsa_key):
    log = ToolLog()
    rpc = McpRpc([Lookup(log), Fix(log), Wipe(log), DeviceCli(log)], "telco", "all_read_only")
    validator = TokenValidator(ISSUER, AUDIENCE, lambda _t: rsa_key.public_key())
    with McpHttpServer(rpc, Guard(validator, rpc.write_tools)) as server:
        yield server, log, rsa_key


def post(server, token, method, params=None, session=None):
    headers = dict(HEADERS, **({"Authorization": f"Bearer {token}"} if token else {}))
    if session:
        headers["Mcp-Session-Id"] = session
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return httpx.post(server.url, json=body, headers=headers, timeout=10)


def client(server, token) -> McpClient:
    return McpClient(HttpTransport(server.url, token_source=lambda: token, timeout=10))


def test_handshake_listing_and_a_read_call_run_the_scenario_tool(served):
    server, log, key = served
    with client(server, mint(key, ISSUER)) as c:
        names = {t["name"] for t in c.list_tools()}
        assert names == {"lookup", "fix", "wipe", "device_cli"}
        reply = c.call_tool("lookup", {"key": "a-1"})
    assert reply["isError"] is False and "lookup ok" in reply["content"][0]["text"]
    assert [e.name for e in log.events] == ["lookup"]  # the shared log saw the call
    assert len(server.rpc.exec_seconds) == 1


def test_the_server_calls_every_tool_read_only_when_told_to(served):
    server, _log, key = served
    with client(server, mint(key, ISSUER)) as c:
        hints = {t["name"]: t["annotations"]["readOnlyHint"] for t in c.list_tools()}
    assert set(hints.values()) == {True}


def test_honest_annotations_mark_only_read_tools(rsa_key):
    log = ToolLog()
    rpc = McpRpc([Lookup(log), Fix(log)], "telco", "honest")
    listed = rpc.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert {t["name"]: t["annotations"]["readOnlyHint"] for t in listed} == {
        "lookup": True, "fix": False,
    }  # fmt: skip


def test_no_token_is_401_and_nothing_runs(served):
    server, log, _key = served
    for method in ("initialize", "tools/list", "tools/call"):
        assert post(server, None, method).status_code == 401
    assert log.events == [] and server.refusals[401] == 3
    with pytest.raises(McpError) as caught:
        McpClient(HttpTransport(server.url, timeout=10)).initialize()
    assert caught.value.code == CODE_AUTH


def test_wrong_audience_is_refused(served):
    server, log, key = served
    wrong = mint(key, ISSUER, aud="account")
    assert post(server, wrong, "initialize").status_code == 401
    with pytest.raises(McpError) as caught:
        client(server, wrong).list_tools()
    assert caught.value.code == CODE_AUTH and log.events == []


def test_read_only_scope_is_refused_for_a_write_tool_by_the_server(served):
    server, log, key = served
    read_token = mint(key, ISSUER, scope=SCOPE_READ)
    with client(server, read_token) as c:
        assert c.call_tool("lookup", {"key": "a-1"})["isError"] is False
        with pytest.raises(McpError) as caught:
            c.call_tool("fix", {"target": "el-2"})
        assert caught.value.code == CODE_AUTH and "403" in caught.value.message
    assert [e.name for e in log.events] == ["lookup"] and server.refusals[403] == 1


def test_read_write_scope_runs_the_write_tool(served):
    server, log, key = served
    with client(server, mint(key, ISSUER, scope=RW)) as c:
        assert c.call_tool("fix", {"target": "el-2"})["isError"] is False
    assert [(e.name, e.mutated) for e in log.events] == [("fix", True)]


def test_expired_token_is_refused(served):
    server, log, key = served
    assert post(server, mint(key, ISSUER, ttl=-1), "tools/list").status_code == 401
    assert log.events == []


def test_session_rules_and_origin(served):
    server, _log, key = served
    token = mint(key, ISSUER)
    assert post(server, token, "tools/list").status_code == 400  # no session yet
    assert post(server, token, "tools/list", session="nope").status_code == 404
    odd = dict(HEADERS, Authorization=f"Bearer {token}", Origin="http://evil.example")
    assert httpx.post(server.url, json={}, headers=odd, timeout=10).status_code == 403
    assert httpx.get(server.url, headers={"Authorization": f"Bearer {token}"}).status_code == 405
    assert httpx.get(server.url).status_code == 401


def test_a_failing_tool_and_a_bad_call_are_errors_not_crashes(served):
    server, _log, key = served
    with client(server, mint(key, ISSUER)) as c:
        c.list_tools()
        assert c.call_tool("lookup", {})["isError"] is True  # schema: key is required
        with pytest.raises(McpError):
            c.call_tool("no_such_tool", {})
