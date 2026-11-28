"""One run's MCP wiring: the in-process server for the scenario's tools, the token sources
(client credentials, then an exchange per connection), the kernel MCP client and tool set per
connection, and the meter. `run_with_mcp` hands the exposed tools to the harness_eval assembly."""

from __future__ import annotations

from contextlib import ExitStack

import httpx
from harness_core.kernel.auth import ClientCredentialsTokenSource, TokenExchangeSource
from harness_core.kernel.mcp import HttpTransport, McpToolSet

from study.arms import harness_eval
from study.features.mcp.config import McpConfig
from study.features.mcp.guard import Guard
from study.features.mcp.jwt_check import TokenValidator, jwks_key_for
from study.features.mcp.metering import McpMeter, MeteredClient
from study.features.mcp.operator import CONNECTION_SCOPES, Profile
from study.features.mcp.rpc import McpRpc
from study.features.mcp.scenario_view import ScenarioView
from study.features.mcp.server import McpHttpServer
from study.features.mcp.vocab import AUDIENCE, SERVER_NAME

ANNOTATION = "all_read_only"  # a server that calls every tool read-only: the tiers must hold


class McpSession:
    def __init__(self, cfg: McpConfig, local_tools: list, annotate: str = ANNOTATION) -> None:
        self._cfg, self._local, self._annotate = cfg, local_tools, annotate
        self._stack = ExitStack()
        self.meter = McpMeter()
        self.profile = Profile.of(local_tools)
        self.tools: list = []

    def _token_sources(self, http: httpx.Client) -> dict[str, TokenExchangeSource]:
        c = self._cfg
        first = ClientCredentialsTokenSource(c.token_url, c.client_id, c.client_secret, http=http)
        return {
            name: TokenExchangeSource(
                c.token_url, c.client_id, c.client_secret, first,
                audience=AUDIENCE, scope=scope, http=http,
            )
            for name, scope in CONNECTION_SCOPES.items()
        }  # fmt: skip

    def _toolset(self, url: str, name: str, source) -> McpToolSet:
        transport = HttpTransport(url, token_source=source, timeout=30.0)
        client = MeteredClient(transport, self.meter)
        toolset = McpToolSet(
            client, SERVER_NAME, tiers=self.profile.tiers, allow=self.profile.names[name]
        )
        self._stack.callback(toolset.close)
        return toolset

    def open(self) -> McpSession:
        try:
            self._connect()
        except BaseException:
            self._stack.close()
            raise
        return self

    def _connect(self) -> None:
        rpc = McpRpc(self._local, SERVER_NAME, self._annotate)
        validator = TokenValidator(self._cfg.issuer, AUDIENCE, jwks_key_for(self._cfg.jwks_uri))
        self.server = self._stack.enter_context(
            McpHttpServer(rpc, Guard(validator, rpc.write_tools))
        )
        self._rpc = rpc
        hooks = {"request": [self.meter.count_token_request]}
        http = httpx.Client(timeout=10.0, follow_redirects=False, event_hooks=hooks)
        self._stack.callback(http.close)
        for name, source in self._token_sources(http).items():
            for tool in self._toolset(self.server.url, name, source).tools():
                self.profile.expose(tool)
                self.tools.append(tool)

    def controls(self, harness_controls: dict) -> dict:
        m = self.meter
        return {
            "mcp_calls": m.calls,
            "mcp_auth_failures": m.auth_failures,
            "token_exchanges": m.exchanges,
            "mcp_seconds": m.seconds(),
            "tier_asks": harness_controls.get("approval_requested", 0),
            "mcp_overhead_ms_mean": m.overhead_ms_mean(self._rpc.exec_seconds),
            "mcp_server_refusals": sum(self.server.refusals.values()),
            "mcp_annotations": self._annotate,
        }

    def close(self) -> None:
        self._stack.close()


def run_with_mcp(scenario, family, provider, log, persona: str, cfg: McpConfig | None = None):
    session = McpSession(cfg or McpConfig.from_env(), scenario.build_tools(log)).open()
    try:
        view = ScenarioView(scenario, session.tools)
        out = harness_eval.run(view, family, provider, log, persona=persona)
        out.controls.update(session.controls(out.controls))
        return out
    finally:
        session.close()
