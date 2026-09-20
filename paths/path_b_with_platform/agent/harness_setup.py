from __future__ import annotations

from harness_core import AgentHarness

from .graph import build_graph
from .schemas import UnderwritingDecision, UnderwritingInput


def build_harness() -> AgentHarness:
    return AgentHarness(
        graph=build_graph(),
        agent_name="insurance-underwriting",
        agent_version="1.0.0",
        input_schema=UnderwritingInput,
        output_schema=UnderwritingDecision,
        config_path="config/harness.yaml",
    )
