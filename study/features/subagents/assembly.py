"""The parent run: harness_eval over the delegating scenario, then the children's share merged in.

Accounting: steps, tokens and tool calls of the row include the children's (the whole run's work);
the controls carry the children's share separately, so the parent's own is the difference."""

from __future__ import annotations

from study.arms import harness_eval
from study.arms.base import ArmOutput
from study.features.subagents.meter import MeteredProvider
from study.features.subagents.scenario_view import DelegatingScenario


def _merge(out: ArmOutput, controls: dict) -> ArmOutput:
    out.tokens_in += controls["child_tokens_in"]
    out.tokens_out += controls["child_tokens_out"]
    out.steps += controls["child_steps"]
    out.tool_calls += controls["child_tool_calls"]
    out.controls.update(controls)
    return out


def run_noc(scenario, family, provider, log, persona: str) -> ArmOutput:
    meter = MeteredProvider(provider)
    view = DelegatingScenario(scenario, provider, meter)
    out = harness_eval.run(view, family, meter, log, persona=persona)
    return _merge(out, view.delegation.controls)
