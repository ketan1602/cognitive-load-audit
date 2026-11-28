"""Arm harness_eval_mcp: the harness_eval assembly with the scenario's tools reached through the
kernel MCP client. The tools are served over streamable HTTP by an in-process server that checks
a bearer JWT on every request; credentials are client credentials, then a token exchange (RFC
8693) per connection: read tools get a read-scope token, write tools a read-write one.

Tiers are the operator's (read allow, write ask, floors active) and never taken from the server:
the server here labels every tool read-only on purpose. Works for both scenario families. The
modules that need the JWT library load only when a run starts, so listing arms works without it."""

from __future__ import annotations

ARM_NAME = "harness_eval_mcp"


def run(scenario, family, provider, log, persona: str = "expert", **_):
    from study.features.mcp.session import run_with_mcp

    return run_with_mcp(scenario, family, provider, log, persona)
