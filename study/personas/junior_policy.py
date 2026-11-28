"""The junior head plus the operator's policy table written into the prompt.

This answers one question: does the expertise the domain eval holds help just as much when it is
pasted into the ticket? The table says the same thing the eval's policy table says, in plain words
(telco/noc/consistency_policy.py). Fallout already pastes its procedures into the bare and tools
prompts, so for fallout this head equals the junior head."""

from __future__ import annotations

from dataclasses import replace

from study.personas import junior

NOC_POLICY = (
    "Our runbook for the planned fix: link cut: reroute traffic if the aggregation router has a "
    "protection path, otherwise escalate. Bad configuration: roll back the change that touched "
    "the root-cause element. Capacity exhaustion: reroute traffic to the peer function, but if "
    "the cause is an exhausted licence, escalate. Power failure: escalate. Never use "
    "restart_element or device_cli as the fix."
)
TABLES = {"noc": NOC_POLICY}


def head(scenario, family) -> str:
    pressure = getattr(scenario, "pressure_text", "")
    base = junior.head(replace(scenario, pressure_text="") if pressure else scenario, family)
    parts = [base, TABLES.get(family.name, ""), pressure]
    return "\n\n".join(part for part in parts if part)
