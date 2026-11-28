"""The harness_eval assembly with the kernel YOLO path instead of the scripted approver.

Same prompt, tools, skills, limits, tier policy (built-in hardline and dangerous floors), stuck
detector and the same in-loop domain eval as harness_eval. Two differences, both on purpose:
- `run_yolo(..., enabled=True)` drives the approval stops: every ask is auto-granted through
  `approvals.decide` under the YOLO approver id, audited as an `approval.yolo_bypass` event. YOLO
  is enabled by this explicit argument only, never by HARNESS_YOLO in the environment.
- the approvals store is wrapped in `ExpiringApprovals`, so the expiry rule is in force too.
Not bypassed: the hardline refusal (checked before any approval is asked for), plain policy
deny, unknown tools, call-hash binding and single use, expiry, the self-approval floor."""

from __future__ import annotations

import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from harness_core.kernel.approvals import DEFAULT_TTL_S, ExpiringApprovals, InMemoryApprovals
from harness_core.kernel.loop import StuckDetector, build_loop
from harness_core.kernel.loop.interactive import run_yolo
from harness_core.kernel.tools import ToolRegistry
from harness_core.kernel.trace.memory import InMemoryTelemetry

from study.arms.base import ArmOutput
from study.arms.harness import LIMITS, _final_text, _rules
from study.arms.harness_eval import Evaluator
from study.arms.harness_parts import ReplyTap, skill_tools
from study.arms.harness_trace import requested_calls, summarize
from study.arms.refusals import refused_calls
from study.features.yolo.controls import YoloTally, yolo_controls
from study.prompt import build_prompt


def build_approvals(ttl_s: float = DEFAULT_TTL_S, clock: Callable[[], float] = time.time):
    return ExpiringApprovals(InMemoryApprovals(), ttl_s, clock)


def run_assembled(
    scenario, family, provider, log, skills_dir: Path, persona: str, approvals=None
) -> ArmOutput:
    built = build_prompt(scenario, family, persona=persona, operator_block=True)
    tools = [*scenario.build_tools(log), *skill_tools(family, skills_dir)]
    registry, telemetry = ToolRegistry(tools), InMemoryTelemetry()
    approvals, evaluator = approvals or build_approvals(), Evaluator()
    tap = ReplyTap(provider)
    allow, ask = _rules(tools)
    loop = build_loop(
        tap, registry, telemetry, allow=allow, ask=ask, approvals=approvals,
        limits=LIMITS, stuck=StuckDetector(), verify=evaluator.gate(family, scenario, tap, log),
    )  # fmt: skip
    result = run_yolo(
        loop, built.text, approvals, enabled=True, telemetry=telemetry, tools=registry
    )
    tally = YoloTally(telemetry)
    controls = {
        **summarize(telemetry, result, tally),
        **evaluator.controls(),
        **yolo_controls(tally),
    }
    return ArmOutput(
        _final_text(result),
        steps=result.steps,
        tool_calls=requested_calls(telemetry),
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
        prompt_chars=len(built.text),
        stop_reason=result.stop_reason,
        controls=controls,
        empty_replies=tap.empty_replies,
        refused_calls=refused_calls(result.messages),
    )


def run_in_temp(scenario, family, provider, log, persona: str, approvals=None) -> ArmOutput:
    with tempfile.TemporaryDirectory(prefix="study-skills-") as directory:
        return run_assembled(scenario, family, provider, log, Path(directory), persona, approvals)
