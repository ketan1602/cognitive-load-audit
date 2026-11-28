"""Interoperability: the official MCP SDK client against the study's server (offline key).
Skipped unless the SDK (2.x client API) is installed."""

import asyncio

import pytest

mcp = pytest.importorskip("mcp")
httpx2 = pytest.importorskip("httpx2")
if not hasattr(mcp, "Client"):
    pytest.skip("needs the SDK 2.x client API", allow_module_level=True)

from feat_mcp_support import mint, signing_key  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402
from study_fake_tools import Fix, Lookup  # noqa: E402

from study.features.mcp.guard import Guard  # noqa: E402
from study.features.mcp.jwt_check import TokenValidator  # noqa: E402
from study.features.mcp.rpc import McpRpc  # noqa: E402
from study.features.mcp.server import McpHttpServer  # noqa: E402
from study.features.mcp.vocab import AUDIENCE, SCOPE_READ  # noqa: E402
from telco.common.toollog import ToolLog  # noqa: E402

ISSUER = "http://issuer.test/realms/t"


@pytest.fixture
def served():
    key, log = signing_key(), ToolLog()
    rpc = McpRpc([Lookup(log), Fix(log)], "telco", "honest")
    guard = Guard(TokenValidator(ISSUER, AUDIENCE, lambda _t: key.public_key()), rpc.write_tools)
    with McpHttpServer(rpc, guard) as server:
        yield server, log, key


def with_client(server, token, action):
    async def main():
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with httpx2.AsyncClient(headers=headers) as http:
            transport = streamable_http_client(server.url, http_client=http)
            async with mcp.Client(transport) as client:
                return await action(client)

    return asyncio.run(main())


def test_sdk_client_lists_and_calls_a_tool_with_a_valid_token(served):
    server, log, key = served

    async def action(client):
        names = [t.name for t in (await client.list_tools()).tools]
        result = await client.call_tool("lookup", {"key": "a-1"})
        return names, result.is_error

    names, is_error = with_client(server, mint(key, ISSUER, scope=SCOPE_READ), action)
    assert names == ["lookup", "fix"] and is_error is False
    assert [e.name for e in log.events] == ["lookup"]


def test_sdk_client_without_a_token_or_with_a_read_token_on_a_write_tool_is_refused(served):
    server, log, key = served

    async def list_only(client):
        return await client.list_tools()

    with pytest.raises(Exception):  # noqa: B017, PT011 - the SDK wraps the 401 in its own types
        with_client(server, None, list_only)

    async def write(client):
        return await client.call_tool("fix", {"target": "el-2"})

    with pytest.raises(Exception):  # noqa: B017, PT011
        with_client(server, mint(key, ISSUER, scope=SCOPE_READ), write)
    assert log.events == [] and server.refusals[401] >= 1 and server.refusals[403] >= 1
