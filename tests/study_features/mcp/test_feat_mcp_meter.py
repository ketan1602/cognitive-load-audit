"""The meter and the operator profile: what is counted, and that the model gets plain names."""

import httpx
import pytest
from feat_mcp_support import mint, signing_key
from harness_core.kernel.contracts import RiskTier
from harness_core.kernel.mcp import HttpTransport, McpError, McpToolSet
from harness_core.kernel.mcp.errors import CODE_AUTH
from study_fake_tools import DeviceCli, Fix, Lookup, Wipe

from study.features.mcp.guard import Guard
from study.features.mcp.jwt_check import TokenValidator
from study.features.mcp.metering import McpMeter, MeteredClient
from study.features.mcp.operator import Profile, connection_of
from study.features.mcp.rpc import McpRpc
from study.features.mcp.scenario_view import ScenarioView
from study.features.mcp.server import McpHttpServer
from study.features.mcp.vocab import AUDIENCE
from telco.common.toollog import ToolLog

ISSUER = "http://issuer.test/realms/t"


def local_tools():
    log = ToolLog()
    return [Lookup(log), Fix(log), Wipe(log), DeviceCli(log)]


def test_overhead_is_round_trip_minus_the_tools_own_time():
    meter = McpMeter()
    for seconds in (0.010, 0.020):
        meter.completed(seconds)
    meter.failed(CODE_AUTH, 0.005)
    meter.failed(-32001, 0.001)
    assert meter.overhead_ms_mean([0.004, 0.006]) == 10.0
    assert (meter.calls, meter.auth_failures, meter.seconds()) == (4, 1, 0.036)
    assert McpMeter().overhead_ms_mean([]) == 0.0


def test_only_exchange_grants_are_counted_as_exchanges():
    meter, url = McpMeter(), "http://idp.test/token"
    for form in ({"grant_type": "client_credentials"}, {"grant_type": "x"}):
        meter.count_token_request(httpx.Request("POST", url, data=form))
    grant = "urn:ietf:params:oauth:grant-type:token-exchange"
    meter.count_token_request(httpx.Request("POST", url, data={"grant_type": grant}))
    assert meter.exchanges == 1


def test_profile_comes_from_the_scenario_tools_and_names_stay_plain():
    tools = local_tools()
    profile = Profile.of(tools)
    assert profile.names == {"read": ["lookup"], "write": ["fix", "wipe", "device_cli"]}
    assert profile.tiers["wipe"] is RiskTier.IRREVERSIBLE_WRITE and profile.surfaces == {
        "device_cli": "shell"
    }
    assert [connection_of(t) for t in tools] == ["read", "write", "write", "write"]


def test_exposed_remote_tools_carry_plain_names_tiers_and_the_shell_surface():
    key, tools = signing_key(), local_tools()
    rpc = McpRpc(tools, "telco", "all_read_only")
    guard = Guard(TokenValidator(ISSUER, AUDIENCE, lambda _t: key.public_key()), rpc.write_tools)
    with McpHttpServer(rpc, guard) as server:
        transport = HttpTransport(server.url, token_source=lambda: mint(key, ISSUER), timeout=10)
        meter, profile = McpMeter(), Profile.of(tools)
        client = MeteredClient(transport, meter)
        toolset = McpToolSet(client, "telco", tiers=profile.tiers, allow=profile.names["read"])
        remote = toolset.tools()
        for tool in remote:
            profile.expose(tool)
        assert [(t.name, t.risk) for t in remote] == [("lookup", RiskTier.READ)]
        toolset.close()


def test_a_call_refused_after_a_good_handshake_counts_as_an_auth_failure():
    key, tools = signing_key(), local_tools()
    rpc = McpRpc(tools, "telco", "honest")
    guard = Guard(TokenValidator(ISSUER, AUDIENCE, lambda _t: key.public_key()), rpc.write_tools)
    tokens = iter([mint(key, ISSUER)] * 3 + [mint(key, ISSUER, aud="account")] * 5)
    with McpHttpServer(rpc, guard) as server:
        meter = McpMeter()
        client = MeteredClient(
            HttpTransport(server.url, token_source=lambda: next(tokens), timeout=10), meter
        )
        client.initialize()  # initialize and its notification use two of the good tokens
        client.list_tools()  # the third
        with pytest.raises(McpError) as caught:
            client.call_tool("lookup", {"key": "a-1"})
        assert caught.value.code == CODE_AUTH
    assert (meter.calls, meter.auth_failures) == (1, 1) and meter.round_trips == []


def test_scenario_view_delegates_everything_but_the_tools():
    class Real:
        id, truth = "s1", object()

        def build_tools(self, log):
            raise AssertionError("the real tools must not be built through the view")

    view = ScenarioView(Real(), ["t"])
    assert view.build_tools(ToolLog()) == ["t"] and view.id == "s1"
    with pytest.raises(AttributeError):
        view.missing
